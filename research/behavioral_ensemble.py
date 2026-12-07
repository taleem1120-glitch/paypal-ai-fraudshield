"""Research-only behavioral ensemble with validation-only selection.
A failed validation gate never opens the fresh synthetic holdout.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, ExtraTreesClassifier
from research.behavioral_risk_benchmark import simulate, SEED, START, CUTS, metrics, thresholds
from research.behavioral_stress import data, indexes
from research.behavioral_robust import MODES, FLOOR, classifier

FRESH=1207202692
WEIGHTS=(0.,.25,.5,.75,1.)

def choose(y,scores,rules,frozen):
    if set(scores)!=set(rules) or set(scores)!=set(frozen) or not scores:
        raise ValueError("scenario mismatch")
    if set(np.unique(y))!={0,1}:
        raise ValueError("both classes required")
    if any(s.shape!=y.shape or not np.isfinite(s).all() for s in scores.values()):
        raise ValueError("invalid scores")
    grid=np.unique(np.concatenate(list(scores.values())))
    feasible=np.ones(len(grid),dtype=bool)
    worst=np.ones(len(grid))
    for mode,s in scores.items():
        order=np.argsort(s,kind="stable")
        pos=np.r_[0,np.cumsum(y[order])]
        ix=np.searchsorted(s[order],grid,side="left")
        tp=pos[-1]-pos[ix]
        fp=len(s)-ix-tp
        pre=np.divide(tp,tp+fp,out=np.zeros(len(grid)),where=(tp+fp)>0)
        rec=tp/pos[-1]
        fpr=fp/(len(y)-pos[-1])
        feasible &= ((pre>=FLOOR)&
                     (rec>=max(rules[mode]["recall"]+.01,frozen[mode]["recall"]))&
                     (fpr<=min(rules[mode]["fpr"],frozen[mode]["fpr"])))
        worst=np.minimum(worst,rec)
    ix=np.flatnonzero(feasible)
    if not len(ix):
        return None
    i=max(ix,key=lambda k:(worst[k],grid[k]))
    return dict(threshold=float(grid[i]),worst_recall=float(worst[i]),
                metrics={m:metrics(y,s,grid[i]) for m,s in scores.items()})

def mix(a,b,w):
    if not 0<=w<=1 or a.shape!=b.shape:
        raise ValueError("invalid ensemble")
    return (1-w)*a+w*b

def passes(candidate,rule,frozen):
    return (candidate["precision"]>=FLOOR and
            candidate["recall"]>=max(rule["recall"]+.01,frozen["recall"]) and
            candidate["fpr"]<=min(rule["fpr"],frozen["fpr"]))

def main():
    dev=[r for r in simulate(SEED) if r[0].occurred<CUTS[1]]
    y=np.array([r[1] for r in dev])
    tr,va=indexes(dev,START,CUTS[0]),indexes(dev,CUTS[0],CUTS[1])
    d={m:data(dev,m) for m in MODES}
    plain=classifier()
    plain.fit(d["original"][0][tr],y[tr])
    plain_scores={m:plain.predict_proba(d[m][0][va])[:,1] for m in MODES}
    rules={m:metrics(y[va],d[m][1][va],60) for m in MODES}
    old,_=thresholds(y[va],plain_scores["original"],rules["original"])
    if old is None or not math.isclose(old["threshold"],.8944877391489622,rel_tol=0,abs_tol=1e-10):
        raise ValueError("frozen comparator not reproduced")
    frozen={m:metrics(y[va],plain_scores[m],old["threshold"]) for m in MODES}
    # Extra randomized trees capture nonlinear interactions; robustness comes
    # from augmentation of training inputs, never from test labels.
    aug=ExtraTreesClassifier(n_estimators=80,max_depth=14,min_samples_leaf=35,
                             max_features=.8,n_jobs=2,random_state=42)
    aug.fit(np.concatenate([d[m][0][tr] for m in MODES]),np.tile(y[tr],len(MODES)))
    aug_scores={m:aug.predict_proba(d[m][0][va])[:,1] for m in MODES}
    diagnostics={}
    for w in WEIGHTS:
        scores={m:mix(plain_scores[m],aug_scores[m],w) for m in MODES}
        diagnostics[str(w)]=choose(y[va],scores,rules,frozen)
    eligible=[(v["worst_recall"],float(w),v) for w,v in diagnostics.items() if v]
    report=dict(provenance="synthetic only",validation=diagnostics,validation_rule=rules,
                validation_frozen=frozen,gate="NO_CANDIDATE",holdout=None,
                limits=["Synthetic noise and labels, no external efficacy.",
                        "Fixed weight grid and common threshold chosen only on validation.",
                        "All four modes must meet precision floor and retain frozen recall and FPR.",
                        "No deployment or automatic decision."])
    if eligible:
        _,w,selected=max(eligible,key=lambda item:(item[0],-item[1]))
        test=simulate(FRESH); ty=np.array([r[1] for r in test])
        te=indexes(test,CUTS[1],CUTS[2]); hold={}
        for m in MODES:
            x,rule=data(test,m)
            p=plain.predict_proba(x[te])[:,1]
            a=aug.predict_proba(x[te])[:,1]
            hold[m]=dict(candidate=metrics(ty[te],mix(p,a,w),selected["threshold"]),
                         rule=metrics(ty[te],rule[te],60),
                         frozen=metrics(ty[te],p,old["threshold"]))
        report.update(weight=w,threshold=selected["threshold"],fresh_seed=FRESH,
                      rows=len(te),fraud=int(ty[te].sum()),holdout=hold,
                      gate="PASS_DESCRIPTIVE" if all(passes(v["candidate"],v["rule"],v["frozen"])
                                                     for v in hold.values()) else "FAIL")
    out=Path(sys.argv[1]);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("ENSEMBLE_BENCHMARK "+json.dumps(report,allow_nan=False),flush=True)

if __name__=="__main__": main()
