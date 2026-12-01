"""Offline ULB-schema research benchmark; not a production fraud detector."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss
from evaluation import evaluate_labeled_predictions

FEATURES = ["Amount"] + [f"V{i}" for i in range(1, 29)]
MAX_BYTES = 200 * 1024 * 1024

def high_confidence_threshold(labels, scores):
    """Maximize validation recall subject to zero observed false alerts.
    No positive validation detections means no high-confidence threshold.
    """
    labels, scores = np.asarray(labels), np.asarray(scores, dtype=float)
    if labels.ndim != 1 or scores.shape != labels.shape or not np.isfinite(scores).all() or not np.isin(labels,[0,1]).all() or set(labels) != {0,1}:
        raise ValueError("Both classes and finite scores required")
    threshold = float(np.nextafter(scores[labels == 0].max(), np.inf))
    return threshold if np.isfinite(threshold) and np.any(scores[labels == 1] >= threshold) else None


def selective_report(validation_labels, validation_scores, labels, scores, review_threshold):
    """Separate high-confidence alerts from manual review; count every row."""
    threshold = high_confidence_threshold(validation_labels, validation_scores)
    labels, scores = np.asarray(labels), np.asarray(scores)
    alerts = np.zeros(len(scores), dtype=bool) if threshold is None else scores >= threshold
    review = (~alerts) & (scores >= review_threshold)
    metrics = evaluate_labeled_predictions(("UNK", bool(y), bool(a)) for y,a in zip(labels,alerts))["overall"]
    triage = evaluate_labeled_predictions(("UNK", bool(y), bool(a or r)) for y,a,r in zip(labels,alerts,review))["overall"]
    n_legitimate = int(np.sum(labels == 0))
    return {"alert_threshold": threshold, "validation_zero_false_alerts_observed": True,
            "validation_alerts": 0 if threshold is None else int(np.sum(np.asarray(validation_scores) >= threshold)),
            "alert_metrics": metrics, "triage_metrics": triage,
            "review_only": int(review.sum()), "review_only_fraud": int(np.sum(review & (labels == 1))),
            "review_only_legitimate": int(np.sum(review & (labels == 0))),
            "low_risk_fraud": int(np.sum((~alerts) & (~review) & (labels == 1))),
            "zero_fp_one_sided_95_upper": float(-np.expm1(np.log(.05)/n_legitimate)) if metrics["fp"] == 0 and n_legitimate else None,
            "zero_alerts_is_not_success": not bool(alerts.any())}


def benchmark(raw, *, provenance, review_fraction=0.01):
    if provenance not in ("synthetic", "authorized_research"):
        raise ValueError("Explicit provenance required")
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("Dataset outside size bounds")
    if not 0 < review_fraction < 1:
        raise ValueError("Invalid review fraction")
    df = pd.read_csv(io.BytesIO(raw))
    if set(df.columns) != set(FEATURES + ["Time", "Class"]) or len(df) > 500000:
        raise ValueError("Unexpected dataset schema or size")
    if not np.isfinite(df.to_numpy(dtype=float)).all() or not df.Class.isin([0, 1]).all():
        raise ValueError("Nonfinite features or invalid labels")
    if (df.Amount < 0).any() or (df.Time < 0).any():
        raise ValueError("Invalid time or amount")
    df = df.sort_values("Time", kind="stable").reset_index(drop=True)
    n = len(df)
    if n < 100:
        raise ValueError("At least 100 rows required")
    a, b = df.Time.iloc[int(n*.6)], df.Time.iloc[int(n*.8)]
    train, val, test = df[df.Time<a], df[(df.Time>=a)&(df.Time<b)], df[df.Time>=b]
    for part in (train,val,test):
        if part.Class.nunique() != 2:
            raise ValueError("Both labels required in every temporal partition")
    # Exact feature duplicates spanning partitions are excluded from later partitions.
    def keys(part):
        return pd.MultiIndex.from_frame(part[FEATURES])
    val = val.loc[~keys(val).isin(keys(train))]
    test = test.loc[~keys(test).isin(keys(pd.concat([train,val])))]
    for part in (val,test):
        if part.Class.nunique() != 2:
            raise ValueError("Both labels required after duplicate exclusion")
    xtr, ytr = train[FEATURES], train.Class
    models = {
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(max_iter=500, random_state=42)),
        "hist_gradient_boosting": HistGradientBoostingClassifier(max_iter=100, max_leaf_nodes=15, random_state=42),
    }
    def measure(vscore, score, probability):
        threshold = float(np.quantile(vscore, 1-review_fraction))
        flags = score >= threshold
        m = evaluate_labeled_predictions(("UNK", bool(y), bool(f)) for y,f in zip(test.Class,flags))["overall"]
        return {"threshold":threshold,"average_precision":float(average_precision_score(test.Class,score)),
                "roc_auc":float(roc_auc_score(test.Class,score)),
                "brier":float(brier_score_loss(test.Class,score)) if probability else None,
                "review_fraction_observed":float(flags.mean()),"metrics":m,
                "selective":selective_report(val.Class.to_numpy(),vscore,test.Class.to_numpy(),score,threshold)}
    results = {"amount_only":measure(val.Amount.to_numpy(),test.Amount.to_numpy(),False)}
    for name, model in models.items():
        model.fit(xtr,ytr)
        results[name] = measure(model.predict_proba(val[FEATURES])[:,1],model.predict_proba(test[FEATURES])[:,1],True)
    return {"schema":"fraudshield-research-benchmark-v2","evaluation_status":"exploratory_reused_holdout","dataset_sha256":hashlib.sha256(raw).hexdigest(),
            "provenance":provenance,"provenance_verified":False,"production_compatible":False,
            "split_counts":{k:{"rows":len(v),"fraud":int(v.Class.sum())} for k,v in
                            (("train",train),("validation",val),("test",test))},
            "time_boundaries":[float(a),float(b)],"target_review_fraction":review_fraction,
            "test_prevalence":float(test.Class.mean()),"models":results}

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",type=Path)
    p.add_argument("--provenance",required=True,choices=["synthetic","authorized_research"])
    args=p.parse_args()
    with args.csv.open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    print(json.dumps(benchmark(raw,provenance=args.provenance),indent=2,sort_keys=True,allow_nan=False))
