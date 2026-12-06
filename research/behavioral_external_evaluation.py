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
                chosen_validation=selected,chosen_test=None,gate="NO_CANDIDATE")
    if selected:
        st=model.predict_proba(te[0])[:,1]
        t=metrics(te[1],st,selected["threshold"],te[3],te[4])
        result["chosen_test"]=t
        result["gate"]="PASS_DESCRIPTIVE" if (t["precision"] is not None
                and t["precision"]>=max(PRECISION_FLOOR,(base_t["precision"] or 0)+.01)
                and t["recall"]>=base_t["recall"]+.01 and t["fpr"]<=base_t["fpr"]) else "FAIL"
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
                    "FPR measured on scored negatives; account clustering not adjusted in Wilson intervals.",
                    "Time boundaries and token/history completeness require owner verification.",
                    "Account overlap is reported; temporal separation alone is not independent-account validation.",
                    "No model persistence or automatic decision."])
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
if __name__=="__main__": main()
