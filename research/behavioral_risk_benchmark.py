"""Behavioral research benchmark, with simulated account activity only.
No deployment, credentials, real records or model serialization.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from research.behavioral_features import Event, extract, DAY, FEATURE_NAMES
from risk_intelligence import Scenario, explain

START=1767225600
CUTS=(START+150*DAY,START+210*DAY,START+270*DAY)
SEED=6042026
FRESH_SEED=70620261
VALIDATION_FPR_MARGIN=.5


def simulate(seed):
    """Overlapping legitimate and attack sessions, including benign bursts and device changes.
    All behavioral inputs are derived from observed events, never labels or attack IDs.
    Conditional distributions are assumptions, not measured customer behavior.
    """
    rng=np.random.default_rng(seed)
    rows=[]
    for i in range(1600):
        tenant="t"+str(i%4)
        account="a"+str(seed)+"-"+str(i)
        base=float(rng.lognormal(4.4,.65))
        normal="d"+str(i)
        other=normal+"-alt"
        seq=0
        def add(t, fraud, device, amount):
            nonlocal seq
            # No source/device token is used as a model feature.
            flags=tuple(bool(rng.random()<p) for p in
                        ((.43,.36,.65) if fraud else (.10,.10,.045)))
            cents=max(1,min(100_000_000_000,int(round(amount*100))))
            e=Event(tenant,account,f"{account}-{seq}",int(t),int(t),cents,device)
            seq+=1
            available=int(t)+int(rng.integers(1,12 if fraud else 5))*DAY
            rows.append((e,int(fraud),flags,available))
        for t in sorted(rng.integers(START,START+270*DAY-86400,60)):
            add(t,False,normal if rng.random()<.87 else other,base*rng.lognormal(0,.65))
        for _ in range(4):
            t=int(rng.integers(START,START+269*DAY))
            dev=other if rng.random()<.4 else normal
            for k in range(int(rng.integers(2,6))):
                add(t+k*int(rng.integers(45,360)),False,dev,base*rng.lognormal(.1,.8))
        if rng.random()<.60:
            t=int(rng.integers(START+30*DAY,START+269*DAY))
            late=t>=CUTS[1]
            # Some attacks use familiar devices or are single purchases, especially later.
            dev=normal if rng.random()<(.40 if late else .25) else normal+"-unseen"
            count=1 if rng.random()<(.27 if late else .18) else int(rng.integers(3,8))
            for k in range(count):
                add(t+k*int(rng.integers(30,180)),True,dev,base*rng.lognormal(.55,1.0))
    rows.sort(key=lambda r:(r[0].observed,r[0].transaction))
    return rows


def metrics(y,s,t):
    p=s>=t
    tp=int(np.sum(p & (y==1))); fp=int(np.sum(p & (y==0)))
    fn=int(np.sum(~p & (y==1))); tn=int(np.sum(~p & (y==0)))
    return dict(threshold=float(t),tp=tp,fp=fp,fn=fn,tn=tn,
                precision=tp/(tp+fp) if tp+fp else 0.,recall=tp/(tp+fn),
                fpr=fp/(fp+tn),ap=float(average_precision_score(y,s)))


def thresholds(y,s,base):
    order=np.argsort(-s,kind="stable")
    ss,ys=s[order],y[order]
    ends=np.flatnonzero(np.r_[ss[:-1]!=ss[1:],True])
    tp=np.cumsum(ys)[ends]; fp=ends+1-tp
    rec=tp/int(y.sum()); pre=tp/(tp+fp); fpr=fp/int((y==0).sum())
    good=np.flatnonzero((rec>=base["recall"]+.01)&(pre>=base["precision"]+.01)&(fpr<=base["fpr"]*VALIDATION_FPR_MARGIN))
    cap=np.flatnonzero(fpr<=base["fpr"]*VALIDATION_FPR_MARGIN)
    def choose(ix):
        if not len(ix): return None
        i=max(ix,key=lambda k:(rec[k],pre[k],-fpr[k]))
        return metrics(y,s,ss[ends[i]])
    return choose(good),choose(cap)


def main():
    # Independent account cohorts, no previous test rows used for any fitting,
    # threshold selection or new test metrics. Fresh cohort retains its own warm-up.
    dev=[r for r in simulate(SEED) if r[0].occurred<CUTS[1]]
    fresh=simulate(FRESH_SEED)
    rows=sorted(dev+fresh,key=lambda r:(r[0].observed,r[0].transaction))
    events=[r[0] for r in rows]
    features=np.asarray(extract(events),dtype=float)
    basic=np.asarray([[math.log1p(r[0].amount_cents/100),*r[2]] for r in rows],dtype=float)
    y=np.asarray([r[1] for r in rows],dtype=int)
    rule=np.asarray([explain(Scenario("benchmark",str(r[0].amount_cents/100),*r[2]))["rule_score"] for r in rows])
    times=np.asarray([r[0].occurred for r in rows]); available=np.asarray([r[3] for r in rows])
    idx=[]
    fresh_mask=np.asarray([r[0].account.startswith("a"+str(FRESH_SEED)+"-") for r in rows])
    for split,(start,end) in enumerate(zip((START,*CUTS[:-1]),CUTS)):
        ix=np.flatnonzero((times>=start)&(times<end)&(available<=end)&(fresh_mask==(split==2)))
        if min(int(y[ix].sum()),int((y[ix]==0).sum()))<30: raise ValueError("insufficient mature labels")
        idx.append(ix)
    tr,va,te=idx
    bv=metrics(y[va],rule[va],60); bt=metrics(y[te],rule[te],60)
    diagnostics={}; eligible=[]
    for name,x in (("same_four_inputs",basic),("behavioral_augmented",np.column_stack([basic,features]))):
        for algo in ("logistic","hgb"):
            key=name+"_"+algo
            model=(make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000)) if algo=="logistic"
                   else HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,
                        min_samples_leaf=80,l2_regularization=5,early_stopping=False,random_state=42))
            model.fit(x[tr],y[tr])
            s=model.predict_proba(x[va])[:,1]
            good,cap=thresholds(y[va],s,bv)
            diagnostics[key]=dict(validation_ap=float(average_precision_score(y[va],s)),
                                  best_fixed_fpr=cap,eligible=good)
            if name=="behavioral_augmented" and good:
                eligible.append((good["recall"],good["precision"],key,model,x,good))
    chosen=None; gate="NO_CANDIDATE"
    if eligible:
        _,_,key,model,x,v=max(eligible,key=lambda z:z[:2])
        scores=model.predict_proba(x[te])[:,1]
        t=metrics(y[te],scores,v["threshold"])
        # Paired cluster bootstrap on accounts; uncertainty only, never selection.
        groups={}
        for i,truth,old,new in zip(te,y[te],rule[te]>=60,scores>=v["threshold"]):
            key_account=(rows[i][0].tenant,rows[i][0].account)
            a=groups.setdefault(key_account,np.zeros(6,dtype=int))
            a+=np.array([int(truth),int(not truth),int(truth and old),
                         int(not truth and old),int(truth and new),int(not truth and new)])
        a=np.stack(list(groups.values()))
        rng=np.random.default_rng(10933); delta=[]
        for _ in range(500):
            pos,neg,tp0,fp0,tp1,fp1=a[rng.integers(0,len(a),len(a))].sum(axis=0)
            if min(pos,neg,tp0+fp0,tp1+fp1):
                delta.append([tp1/pos-tp0/pos,tp1/(tp1+fp1)-tp0/(tp0+fp0),(fp1-fp0)/neg])
        intervals=np.quantile(delta,[.025,.975],axis=0).T.tolist() if len(delta)>=450 else None
        chosen=dict(name=key,validation=v,test=t,paired_account_bootstrap95_delta=intervals,
                    bootstrap_order=["recall","precision","fpr"],bootstrap_replicates=len(delta))
        gate=("PASS_DESCRIPTIVE" if t["recall"]>=bt["recall"]+.01 and
              t["precision"]>=bt["precision"]+.01 and t["fpr"]<=bt["fpr"] else "FAIL")
    # Hash generated data without retaining records.
    h=hashlib.sha256()
    for e,label,flags,avail in rows:
        h.update((json.dumps([e.tenant,e.account,e.transaction,e.occurred,e.observed,e.amount_cents,e.device,
                             label,flags,avail],separators=(",",":"))+"\n").encode())
    report=dict(provenance="synthetic account histories only",seed=SEED,fresh_test_seed=FRESH_SEED,validation_fpr_margin=VALIDATION_FPR_MARGIN,events=len(rows),
                sha256=h.hexdigest(),behavioral_features=FEATURE_NAMES,
                partitions=[dict(rows=len(ix),fraud=int(y[ix].sum())) for ix in idx],
                excluded_warmup_or_immature=len(rows)-sum(map(len,idx)),baseline_validation=bv,baseline_test=bt,
                candidates=diagnostics,chosen=chosen,holdout_gate=gate,
                limits=["Simulator explicitly assumes fraud bursts and device changes; not evidence of real-world efficacy.",
                        "Train and validation share simulated accounts; fresh test uses entirely separate simulated accounts. Same simulation assumptions remain.",
                        "No source labels used in feature extraction; no automatic decisions or deployment.",
                        "Production data, consent, observation completeness, bounded streaming state and independent audit remain required."])
    out=Path(sys.argv[1]);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("BEHAVIORAL_BENCHMARK "+json.dumps(report,allow_nan=False),flush=True)
if __name__=="__main__": main()
