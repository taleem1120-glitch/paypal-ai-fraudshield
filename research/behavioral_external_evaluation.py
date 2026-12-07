"""Authorized offline behavioral evaluation. Outputs aggregate metrics only.
Research, not production scoring. Do not commit private datasets or models.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score
from research.behavioral_data_intake import read, cohorts
from risk_intelligence import Scenario, explain
from risk_evaluation import wilson

PRECISION_FLOOR=.95

def metrics(y,s,t,total_pos,total):
    p=s>=t
    tp=int(np.sum(p & (y==1))); fp=int(np.sum(p & (y==0)))
    fn=int(np.sum(~p & (y==1))); tn=int(np.sum(~p & (y==0)))
    return dict(threshold=float(t),tp=tp,fp=fp,fn_scored=fn,tn=tn,
                fraud_not_detected_total=int(total_pos-tp),
                coverage=len(y)/total,precision=tp/(tp+fp) if tp+fp else None,
                precision_wilson95=wilson(tp,tp+fp),
                recall=tp/total_pos,fpr=fp/(fp+tn),
                fpr_all_mature=fp/(total-total_pos),
                positive_coverage=(tp+fn)/total_pos,
                negative_coverage=(fp+tn)/(total-total_pos),
                abstained_fraud=int(total_pos-tp-fn),
                abstained_legitimate=int(total-total_pos-fp-tn),
                ap_scored=float(average_precision_score(y,s)))

def choose(y,s,base,total_pos,total):
    order=np.argsort(-s,kind="stable")
    ss,ys=s[order],y[order]
    ends=np.flatnonzero(np.r_[ss[:-1]!=ss[1:],True])
    tp=np.cumsum(ys)[ends]; fp=ends+1-tp
    recall=tp/total_pos; precision=tp/(tp+fp); fpr=fp/int((y==0).sum())
    eligible=np.flatnonzero((precision>=max(PRECISION_FLOOR,(base["precision"] or 0)+.01))
                 &(recall>=base["recall"]+.01)&(fpr<=base["fpr"]*.5))
    if not len(eligible): return None
    i=max(eligible,key=lambda k:(recall[k],precision[k],-fpr[k]))
    return metrics(y,s,ss[ends[i]],total_pos,total)

def paired_account_uncertainty(rows, mature, scored, old_alert, new_alert, *, replicates=500):
    """Aggregate within accounts, then resample whole accounts on the holdout.
    Results are diagnostics, not a guarantee under temporal or cross-account dependence.
    No identifiers or per-account counts are returned.
    """
    if len(scored)!=len(old_alert) or len(scored)!=len(new_alert):
        raise ValueError("misaligned holdout predictions")
    groups={}
    for i in mature:
        r=rows[i]
        key=(r.event.tenant,r.event.account)
        counts=groups.setdefault(key,np.zeros(6,dtype=np.int64))
        counts[int(r.label==0)]+=1
    for i,old,new in zip(scored,old_alert,new_alert):
        r=rows[i]
        counts=groups[(r.event.tenant,r.event.account)]
        counts[2+int(r.label==0)]+=int(old)
        counts[4+int(r.label==0)]+=int(new)
    result={"account_clusters":len(groups),"valid_replicates":0,
            "precision_delta95":None,"recall_delta95":None,"fpr_delta95":None,
            "candidate_precision95":None}
    if len(groups)<30:
        return result
    counts=np.stack(list(groups.values()))
    rng=np.random.default_rng(12072026)
    draws=[]
    for _ in range(replicates):
        pos,neg,tp0,fp0,tp1,fp1=counts[rng.integers(0,len(counts),len(counts))].sum(axis=0)
        if min(pos,neg,tp0+fp0,tp1+fp1)>0:
            draws.append((tp1/(tp1+fp1)-tp0/(tp0+fp0),
                          (tp1-tp0)/pos,(fp1-fp0)/neg,tp1/(tp1+fp1)))
    result["valid_replicates"]=len(draws)
    if len(draws)>=math.ceil(.95*replicates):
        intervals=np.quantile(draws,[.025,.975],axis=0).T.tolist()
        for key,interval in zip(("precision_delta95","recall_delta95","fpr_delta95",
                                 "candidate_precision95"),intervals):
            result[key]=interval
    return result

def evidence_gate(point_gate, chosen, uncertainty):
    """Conservative internal evidence screen; cannot certify commercial efficacy."""
    if point_gate!="PASS_DESCRIPTIVE":
        return "HOLD_POINT_METRICS"
    if not chosen or not uncertainty or uncertainty["candidate_precision95"] is None:
        return "HOLD_INSUFFICIENT_CLUSTER_EVIDENCE"
    if (chosen["precision_wilson95"][0]<PRECISION_FLOOR
            or uncertainty["candidate_precision95"][0]<PRECISION_FLOOR
            or uncertainty["precision_delta95"][0]<=0
            or uncertainty["recall_delta95"][0]<=0
            or uncertainty["fpr_delta95"][1]>0):
        return "HOLD_UNCERTAINTY"
    return "PASS_INTERNAL_EVIDENCE_SCREEN"

def evaluate(rows,cutoffs):
    features,parts=cohorts(rows,cutoffs)
    sets=[]; summary=[]; account_sets=[]
    for p in parts:
        ids=p["scored"]; mature=p["mature"]
        y=np.asarray([rows[i].label for i in ids],dtype=int)
        positives=sum(rows[i].label for i in mature)
        if min(int(y.sum()),int((y==0).sum()))<30:
            raise ValueError("insufficient mature scored classes")
        x=np.asarray([[math.log1p(rows[i].event.amount_cents/100),*rows[i].flags,*features[i]]
                      for i in ids])
        rule=np.asarray([explain(Scenario("offline",str(rows[i].event.amount_cents/100),
                       *map(bool,rows[i].flags)))["rule_score"] for i in ids])
        sets.append((x,y,rule,positives,len(mature)))
        account_sets.append({(rows[i].event.tenant,rows[i].event.account) for i in ids})
        summary.append(dict(events=len(p["period"]),mature=len(mature),scored=len(ids),
                            mature_fraud=positives,unknown_or_late=len(p["period"])-len(mature)))
    tr,va,te=sets
    base_v=metrics(va[1],va[2],60,va[3],va[4]);base_t=metrics(te[1],te[2],60,te[3],te[4])
    model=HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,
                    min_samples_leaf=80,l2_regularization=5,early_stopping=False,random_state=42)
    model.fit(tr[0],tr[1])
    sv=model.predict_proba(va[0])[:,1]
    selected=choose(va[1],sv,base_v,va[3],va[4])
    result=dict(partitions=summary,account_overlap={"test_vs_train":len(account_sets[2]&account_sets[0]),
                "test_vs_validation":len(account_sets[2]&account_sets[1])},baseline_validation=base_v,baseline_test=base_t,
                chosen_validation=selected,chosen_test=None,gate="NO_CANDIDATE",
                account_uncertainty=None,evidence_screen="HOLD_POINT_METRICS")
    if selected:
        st=model.predict_proba(te[0])[:,1]
        t=metrics(te[1],st,selected["threshold"],te[3],te[4])
        result["chosen_test"]=t
        result["account_uncertainty"]=paired_account_uncertainty(
            rows,parts[2]["mature"],parts[2]["scored"],te[2]>=60,st>=selected["threshold"])
        result["gate"]="PASS_DESCRIPTIVE" if (t["precision"] is not None
                and t["precision"]>=max(PRECISION_FLOOR,(base_t["precision"] or 0)+.01)
                and t["recall"]>=base_t["recall"]+.01 and t["fpr"]<=base_t["fpr"]) else "FAIL"
    result["evidence_screen"]=evidence_gate(result["gate"],result["chosen_test"],result["account_uncertainty"])
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",required=True,type=Path)
    p.add_argument("--cutoffs",required=True,nargs=3,type=int)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    if args.csv.resolve()==args.out.resolve():
        p.error("output must not overwrite the input dataset")
    rows,digest=read(args.csv)
    report=evaluate(rows,args.cutoffs)
    report.update(dataset_sha256=digest,cutoffs=args.cutoffs,
                  provenance="owner-supplied, not independently authenticated",
                  limitations=["Not proof of permission or real-world performance.",
                    "Unlabeled and late-labeled records excluded from metrics, retained for prior history.",
                    "Missing flags abstain; recall includes missed mature positives.",
                    "Both scored-only and all-mature FPR reported; abstention does not count as a false alert.",
                    "Account bootstrap percentile intervals and Wilson intervals are diagnostics; not guarantees under dependence, bias or drift.",
                    "Internal evidence screen is not independent validation, regulatory certification or promotion.",
                    "Time boundaries and token/history completeness require owner verification.",
                    "Account overlap is reported; temporal separation alone is not independent-account validation.",
                    "No model persistence or automatic decision."])
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
if __name__=="__main__": main()
