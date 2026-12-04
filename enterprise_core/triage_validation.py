"""Offline threshold selection for the actual enterprise USD schema.
No production policy change. Validation and holdout must be independently labeled.
"""
import argparse
import hashlib
import json
from pathlib import Path
from uuid import UUID
from collections import Counter
from .api import TransactionInput, assess
from .holdout_evaluation import MAX_BYTES, FIELDS, _utc, _metrics

def read_rows(raw, cutoff):
    if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_BYTES:
        raise ValueError("Invalid dataset size")
    rows=[]
    seen=set()
    boundary=_utc(cutoff)
    for i,line in enumerate(raw.splitlines(),1):
        try:
            r=json.loads(line)
            if not isinstance(r,dict) or set(r)!=FIELDS or type(r["label"]) is not bool:
                raise ValueError("Invalid schema")
            key=UUID(r["id"])
            when=_utc(r["observed_at"])
            if key in seen or when<=boundary:raise ValueError("Duplicate or pre-cutoff row")
            tx=TransactionInput.model_validate(r["transaction"])
            score=assess(tx)["rule_score"]
        except (ValueError,TypeError,KeyError,AttributeError):
            raise ValueError(f"Invalid row {i}") from None
        seen.add(key)
        rows.append((key,when,r["label"],tx.currency,score))
    if not rows:raise ValueError("Empty dataset")
    return rows

def select_threshold(rows, max_fpr, max_alert_fraction):
    if not 0<=max_fpr<1 or not 0<max_alert_fraction<=1:raise ValueError("Invalid budgets")
    usd=[r for r in rows if r[3]=="USD"]
    scored=[r for r in usd if r[4] is not None]
    negatives=sum(not r[2] for r in scored)
    positives=sum(r[2] for r in usd)
    if not positives or not any(not r[2] for r in usd):
        raise ValueError("Both USD labels required")
    if not negatives:
        return None
    positive_counts=Counter(r[4] for r in scored if r[2])
    negative_counts=Counter(r[4] for r in scored if not r[2])
    candidates=[]
    tp=fp=0
    for threshold in sorted(positive_counts.keys() | negative_counts.keys(),reverse=True):
        tp+=positive_counts[threshold];fp+=negative_counts[threshold]
        if tp and fp/negatives<=max_fpr and (tp+fp)/len(usd)<=max_alert_fraction:
            candidates.append((tp,-(tp+fp),threshold))
    return max(candidates)[2] if candidates else None

def monitor(reference,current,threshold,max_fpr,max_alert_fraction, *, holdout_report=None):
    """Compare fixed USD score categories and missing data, not predicted accuracy."""
    def distribution(rows):
        counts=Counter("unscored" if r[4] is None else str(r[4]) for r in rows if r[3]=="USD")
        return counts,sum(counts.values())
    a,na=distribution(reference);b,nb=distribution(current)
    distance=None if not na or not nb else .5*sum(abs(a[k]/na-b[k]/nb) for k in a.keys()|b.keys())
    if holdout_report is None:
        holdout_report = report(current, threshold)
    metrics=holdout_report["by_currency"].get("USD",{}).get("candidate")
    scored_fpr = metrics["false_positive_rate_scored"] if metrics else None
    return {"current_scored_fpr_budget_exceeded": None if scored_fpr is None else scored_fpr > max_fpr,
            "reference_usd_rows":na,"current_usd_rows":nb,"score_total_variation":distance,
            "reference_unscored":a["unscored"],"current_unscored":b["unscored"],
            "current_fpr_budget_exceeded":None if not metrics or metrics["false_positive_rate_all_legitimate"] is None else metrics["false_positive_rate_all_legitimate"]>max_fpr,
            "current_alert_capacity_exceeded":None if not metrics else metrics["review_rate"]>max_alert_fraction,
            "descriptive_only":True,"automatic_policy_change":False}

def report(rows, threshold):
    def one(items):
        def flag(r):
            return None if r[4] is None else threshold is not None and r[4]>=threshold
        candidate=_metrics("ALL",[(r[2],flag(r)) for r in items])
        baseline=_metrics("ALL",[(r[2],None if r[4] is None else r[4]>=60) for r in items])
        review=[r for r in items if r[4] is None or (not flag(r) and r[4]>=30)]
        misses=sum(r[2] and r[4] is not None and not flag(r) and r[4]<30 for r in items)
        alerts = candidate["tp"] + candidate["fp"]
        queued = alerts + len(review)
        workload = {
            "alert_rows": alerts, "manual_only_rows": len(review), "total_queued": queued,
            "fraction_queued": queued / len(items) if items else None,
            "legitimate_queued": candidate["fp"] + sum(not r[2] for r in review),
        }
        return {"workload":workload,"candidate":candidate,"baseline_high":baseline,"review_only":len(review),
                "review_only_fraud":sum(r[2] for r in review),"fraud_outside_alert_and_review":misses}
    return {"overall":one(rows),"by_currency":{k:one([r for r in rows if r[3]==k]) for k in sorted({r[3] for r in rows})}}

def evaluate(validation,holdout,cutoff,*,provenance,max_fpr=.001,max_alert_fraction=.01,max_queue_fraction=None):
    if provenance not in ("synthetic","authorized_holdout"):raise ValueError("Explicit provenance required")
    if max_queue_fraction is not None and not 0 <= max_queue_fraction <= 1:
        raise ValueError("Queue fraction must be between zero and one")
    v=read_rows(validation,cutoff);h=read_rows(holdout,cutoff)
    if max(r[1] for r in v)>=min(r[1] for r in h) or {r[0] for r in v}&{r[0] for r in h}:
        raise ValueError("Partitions overlap or are not chronological")
    threshold=select_threshold(v,max_fpr,max_alert_fraction)
    holdout_report = report(h, threshold)
    monitoring = monitor(v, h, threshold, max_fpr, max_alert_fraction, holdout_report=holdout_report)
    queued_fraction = holdout_report["overall"]["workload"]["fraction_queued"]
    monitoring["all_currency_queue_capacity_exceeded"] = (
        None if max_queue_fraction is None else queued_fraction > max_queue_fraction
    )
    return {"schema":"fraudshield.enterprise-triage-research.v1","policy":"manual-usd-v1",
            "research_only":True,"production_policy_changed":False,"provenance":provenance,
            "provenance_verified":False,"validation_sha256":hashlib.sha256(validation).hexdigest(),
            "holdout_sha256":hashlib.sha256(holdout).hexdigest(),"threshold":threshold,
            "no_automatic_alert_threshold":threshold is None,
            "budgets":{"max_validation_fpr":max_fpr,"max_validation_alert_fraction":max_alert_fraction,
                       "max_all_currency_queue_fraction":max_queue_fraction},
            "threshold_fpr_denominator":"scored_legitimate_usd",
            "validation":report(v,threshold),"holdout":holdout_report,
            "monitoring":monitoring}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("validation",type=Path);p.add_argument("holdout",type=Path)
    p.add_argument("--cutoff",required=True);p.add_argument("--provenance",required=True,choices=["synthetic","authorized_holdout"])
    p.add_argument("--max-queue-fraction", type=float, help="Maximum fraction of all holdout transactions staff can review (0 to 1)")
    a=p.parse_args()
    try:
        with a.validation.open("rb") as f:v=f.read(MAX_BYTES+1)
        with a.holdout.open("rb") as f:h=f.read(MAX_BYTES+1)
        print(json.dumps(evaluate(v,h,a.cutoff,provenance=a.provenance,max_queue_fraction=a.max_queue_fraction),sort_keys=True,indent=2,allow_nan=False))
    except (OSError,ValueError):p.exit(2,"Invalid validation or holdout dataset.\n")
if __name__=="__main__":main()
