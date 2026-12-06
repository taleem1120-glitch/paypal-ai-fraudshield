"""Research-only stress test of frozen behavioral classifier and manual review tier.
Synthetic histories, no deployment or actual financial decisions.
"""
import json
import math
import sys
from dataclasses import replace
from pathlib import Path
import numpy as np
from scipy.stats import beta
from sklearn.ensemble import HistGradientBoostingClassifier
from research.behavioral_risk_benchmark import simulate, SEED, START, CUTS, thresholds, metrics
from research.behavioral_features import extract
from risk_intelligence import Scenario, explain

FRESH=88162026
PREVALENCES=(.001,.005,.01,.03)
REVIEW_FRACTION=.02

def conditional_precision(recall,fpr,p):
    d=recall*p+fpr*(1-p)
    return recall*p/d if d else None

def upper_binomial(k,n):
    if not 0<=k<=n or n<=0: raise ValueError("invalid counts")
    return 1. if k==n else float(beta.ppf(.95,k+1,n-k))

def lower_binomial(k,n):
    if not 0<=k<=n or n<=0: raise ValueError("invalid counts")
    return 0. if k==0 else float(beta.ppf(.05,k,n-k+1))

def describe(m):
    n=m["fp"]+m["tn"]; pos=m["tp"]+m["fn"]
    u=upper_binomial(m["fp"],n); l=lower_binomial(m["tp"],pos)
    return dict(**m,fpr_upper95_iid=u,recall_lower95_iid=l,
                sensitivity=[dict(prevalence=p,precision_at_fixed_rates=conditional_precision(m["recall"],m["fpr"],p),
                    conservative_iid_sensitivity=conditional_precision(l,u,p)) for p in PREVALENCES])

def data(rows,mode="original"):
    rng=np.random.default_rng(63428)
    events=[]; basic=[]; rule=[]
    for e,_,flags,_ in rows:
        if mode in ("missing_device","combined") and rng.random()<.40:
            e=replace(e,device=None)
        if mode in ("noisy_flags","combined"):
            flags=tuple(not f if rng.random()<.08 else f for f in flags)
        events.append(e)
        basic.append([math.log1p(e.amount_cents/100),*flags])
        rule.append(explain(Scenario("stress",str(e.amount_cents/100),*flags))["rule_score"])
    return np.column_stack([basic,extract(events)]),np.asarray(rule)

def indexes(rows,lo,hi):
    return np.asarray([i for i,(e,y,f,a) in enumerate(rows) if lo<=e.observed<hi and a<=hi])

def review_threshold(y,s,high):
    # A second queue only, never an automatic fraud decision. Budget includes high tier.
    order=np.argsort(-s,kind="stable"); ss=s[order]
    ends=np.flatnonzero(np.r_[ss[:-1]!=ss[1:],True])
    allowed=ends[(ends+1)<=math.floor(REVIEW_FRACTION*len(s))]
    if not len(allowed): return high
    return min(high,float(ss[allowed[-1]]))

def review_metrics(y,s,hi,lo):
    high=s>=hi; queue=(s>=lo)&~high
    return dict(additional_review_count=int(queue.sum()),
                additional_fraud_in_review=int(np.sum(queue&(y==1))),
                review_precision=float(y[queue].mean()) if queue.any() else None,
                combined_routing_fraction=float(np.mean(high|queue)),
                combined_fraud_routed_fraction=float(np.sum((high|queue)&(y==1))/y.sum()))

def main():
    dev=[r for r in simulate(SEED) if r[0].occurred<CUTS[1]]
    test=simulate(FRESH)
    x,rule=data(dev); y=np.array([r[1] for r in dev])
    tr=indexes(dev,START,CUTS[0]); va=indexes(dev,CUTS[0],CUTS[1])
    model=HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,min_samples_leaf=80,
                    l2_regularization=5,early_stopping=False,random_state=42)
    model.fit(x[tr],y[tr])
    sv=model.predict_proba(x[va])[:,1]
    base=metrics(y[va],rule[va],60)
    chosen,_=thresholds(y[va],sv,base)
    if chosen is None: raise ValueError("no frozen candidate on validation")
    high=chosen["threshold"]
    low=review_threshold(y[va],sv,high)
    if not math.isclose(high,.8944877391489622,rel_tol=0,abs_tol=1e-10):
        raise ValueError("frozen candidate threshold not reproduced")
    ty=np.array([r[1] for r in test]); te=indexes(test,CUTS[1],CUTS[2])
    results={}
    for mode in ("original","missing_device","noisy_flags","combined"):
        xt,rt=data(test,mode); st=model.predict_proba(xt[te])[:,1]
        results[mode]=dict(baseline=describe(metrics(ty[te],rt[te],60)),
                           high=describe(metrics(ty[te],st,high)),
                           manual_review=review_metrics(ty[te],st,high,low))
    report=dict(provenance="synthetic only",fresh_seed=FRESH,test_rows=len(te),test_fraud=int(ty[te].sum()),
                frozen_high_threshold=high,review_threshold=low,validation_review_budget=REVIEW_FRACTION,
                validation_review=review_metrics(y[va],sv,high,low),scenarios=results,
                limits=["Stress masks device fields in 40% and flips each flag with 8% probability independently; assumed perturbations, not measured banking shift.",
                    "Same fixed holdout used for paired stress comparisons, no retuning. No human review performed: routed fraud is not confirmed detected fraud.",
                    "Precision sensitivity is analytic at assumed prevalence and unchanged conditional rates, not a sampled low-prevalence dataset.",
                    "Binomial bounds are one-sided marginal IID diagnostics, not joint or cluster-adjusted guarantees.",
                    "No production promotion or data access."])
    out=Path(sys.argv[1]);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("STRESS_BENCHMARK "+json.dumps(report,allow_nan=False),flush=True)
if __name__=="__main__": main()
