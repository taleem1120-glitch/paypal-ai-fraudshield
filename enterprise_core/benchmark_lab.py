"""Offline ULB-schema research benchmark; not a production fraud detector."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, ExtraTreesClassifier
from time import perf_counter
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


def budget_threshold(labels, scores, *, max_false_positive_rate=0.001, max_review_fraction=0.01):
    """Choose maximum validation recall within explicit alert and false-positive budgets.
    Score ties are indivisible. No feasible true alert means abstain from automatic alerts.
    """
    y=np.asarray(labels)
    s=np.asarray(scores,dtype=float)
    if y.ndim!=1 or s.shape!=y.shape or not np.isfinite(s).all() or not np.isin(y,[0,1]).all() or set(y)!={0,1}:
        raise ValueError("Both classes and finite scores required")
    if not 0<=max_false_positive_rate<1 or not 0<max_review_fraction<=1:
        raise ValueError("Invalid budgets")
    order=np.argsort(-s,kind="stable")
    ys,ss=y[order],s[order]
    ends=np.flatnonzero(np.r_[ss[1:]!=ss[:-1],True])
    tp=np.cumsum(ys==1)[ends]
    fp=np.cumsum(ys==0)[ends]
    feasible=(fp<=max_false_positive_rate*np.sum(y==0)) & (ends+1<=max_review_fraction*len(y)) & (tp>0)
    candidates=np.flatnonzero(feasible)
    if not len(candidates):
        return None
    # For identical recall, prefer fewer alerts (higher threshold).
    best=candidates[np.argmax(tp[candidates])]
    return float(ss[ends[best]])

def capacity_threshold(scores, fraction):
    """Highest coverage under validation capacity without splitting tied scores."""
    s=np.asarray(scores,dtype=float)
    if s.ndim!=1 or not len(s) or not np.isfinite(s).all() or not 0<fraction<=1:
        raise ValueError("Invalid review capacity input")
    ordered=np.sort(s)[::-1]
    ends=np.flatnonzero(np.r_[ordered[1:]!=ordered[:-1],True])
    feasible=ends[ends+1<=fraction*len(s)]
    return float(ordered[feasible[-1]]) if len(feasible) else None

def score_drift(reference, current, *, bins=10):
    """Descriptive distribution drift using frozen reference quantile boundaries.
    No automatic retraining or inferred fraud accuracy.
    """
    a,b=np.asarray(reference,dtype=float),np.asarray(current,dtype=float)
    if a.ndim!=1 or b.ndim!=1 or not len(a) or not len(b) or not np.isfinite(a).all() or not np.isfinite(b).all() or not 2<=bins<=20:
        raise ValueError("Invalid drift sample")
    cuts=np.unique(np.quantile(a,np.linspace(0,1,bins+1)[1:-1]))
    # Include outliers in outer bins and keep ties together.
    p=np.bincount(np.searchsorted(cuts,a,side="right"),minlength=len(cuts)+1)
    q=np.bincount(np.searchsorted(cuts,b,side="right"),minlength=len(cuts)+1)
    ps=p/len(a);qs=q/len(b)
    return {"reference_rows":len(a),"current_rows":len(b),"bins":len(p),
            "total_variation":float(.5*np.abs(ps-qs).sum()),
            "reference_counts":p.tolist(),"current_counts":q.tolist(),
            "below_reference_min":int(np.sum(b<a.min())),
            "above_reference_max":int(np.sum(b>a.max())),
            "descriptive_only":True}

def budget_report(vlabels, vscores, labels, scores, review_threshold):
    y=np.asarray(labels); s=np.asarray(scores)
    threshold=budget_threshold(vlabels,vscores)
    alerts=np.zeros(len(s),dtype=bool) if threshold is None else s>=threshold
    review=(~alerts)&(s>=review_threshold) if review_threshold is not None else np.zeros(len(s),dtype=bool)
    metrics=evaluate_labeled_predictions(("UNK",bool(a),bool(b)) for a,b in zip(y,alerts))["overall"]
    vy=np.asarray(vlabels); vs=np.asarray(vscores)
    va=np.zeros(len(vs),dtype=bool) if threshold is None else vs>=threshold
    return {"threshold":threshold,"max_validation_fpr":0.001,"max_validation_alert_fraction":0.01,
            "validation_fp":int(np.sum(va&(vy==0))),"validation_alerts":int(va.sum()),
            "validation_tp":int(np.sum(va&(vy==1))),"alert_metrics":metrics,
            "validation_review_threshold":review_threshold,
            "validation_combined_workload":int(np.sum(va | ((vs>=review_threshold) if review_threshold is not None else np.zeros(len(vs),dtype=bool)))),
            "holdout_combined_workload":int(np.sum(alerts|review)),
            "holdout_combined_workload_fraction":float(np.mean(alerts|review)),
            "holdout_alert_budget_exceeded":float(np.mean(alerts))>0.01,
            "holdout_fpr_target_exceeded":metrics["false_positive_rate_all_legitimate"] is not None and metrics["false_positive_rate_all_legitimate"]>0.001,
            "score_drift":score_drift(vs,s),
            "review_only":int(review.sum()),"review_only_fraud":int(np.sum(review&(y==1))),
            "missed_fraud_after_review":int(np.sum((~alerts)&(~review)&(y==1))),
            "no_alerts":not bool(alerts.any()),"research_only":True}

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
        "balanced_logistic": make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced",max_iter=500,random_state=42)),
        "extra_trees": ExtraTreesClassifier(n_estimators=64,max_depth=18,min_samples_leaf=2,max_features="sqrt",class_weight="balanced",n_jobs=2,random_state=42),
    }
    def measure(vscore, score, probability):
        threshold = float(np.quantile(vscore, 1-review_fraction))
        flags = score >= threshold
        m = evaluate_labeled_predictions(("UNK", bool(y), bool(f)) for y,f in zip(test.Class,flags))["overall"]
        return {"threshold":threshold,"average_precision":float(average_precision_score(test.Class,score)),
                "roc_auc":float(roc_auc_score(test.Class,score)),
                "brier":float(brier_score_loss(test.Class,score)) if probability else None,
                "review_fraction_observed":float(flags.mean()),"metrics":m,
                "selective":selective_report(val.Class.to_numpy(),vscore,test.Class.to_numpy(),score,threshold),
                "budgeted":budget_report(val.Class.to_numpy(),vscore,test.Class.to_numpy(),score,capacity_threshold(vscore,review_fraction))}
    results = {"amount_only":measure(val.Amount.to_numpy(),test.Amount.to_numpy(),False)}
    predictions = {}
    validation_rank = {}
    for name, model in models.items():
        start=perf_counter()
        model.fit(xtr,ytr)
        train_seconds=perf_counter()-start
        start=perf_counter()
        vscore=model.predict_proba(val[FEATURES])[:,1]
        score=model.predict_proba(test[FEATURES])[:,1]
        inference_seconds=perf_counter()-start
        predictions[name]=(vscore,score)
        validation_rank[name]=float(average_precision_score(val.Class,vscore))
        results[name]=measure(vscore,score,name!="balanced_logistic")
        results[name]["validation_average_precision"]=validation_rank[name]
        results[name]["timing"]={"fit_seconds":train_seconds,"validation_and_test_seconds":inference_seconds,"rows":len(val)+len(test)}
    # Fixed blend; no holdout-based selection or weight tuning.
    names=("logistic","extra_trees")
    vblend=(predictions[names[0]][0]+predictions[names[1]][0])/2
    blend=(predictions[names[0]][1]+predictions[names[1]][1])/2
    results["fixed_blend"]=measure(vblend,blend,False)
    validation_rank["fixed_blend"]=float(average_precision_score(val.Class,vblend))
    results["fixed_blend"]["validation_average_precision"]=validation_rank["fixed_blend"]
    selected=max(validation_rank,key=lambda k:(validation_rank[k],k))
    feasible=[k for k in validation_rank if results[k]["budgeted"]["validation_tp"]>0]
    selected_budget=max(feasible,key=lambda k:(results[k]["budgeted"]["validation_tp"],-results[k]["budgeted"]["validation_fp"],validation_rank[k],k)) if feasible else None
    return {"schema":"fraudshield-research-benchmark-v2","evaluation_status":"exploratory_reused_holdout","dataset_sha256":hashlib.sha256(raw).hexdigest(),
            "provenance":provenance,"provenance_verified":False,"production_compatible":False,
            "split_counts":{k:{"rows":len(v),"fraud":int(v.Class.sum())} for k,v in
                            (("train",train),("validation",val),("test",test))},
            "time_boundaries":[float(a),float(b)],"target_review_fraction":review_fraction,
            "test_prevalence":float(test.Class.mean()),"models":results,
            "validation_selected_model":selected,"selection_metric":"validation_average_precision",
            "validation_budget_selected_model":selected_budget,
            "budget_selection_metric":"max validation true alerts, then min false alerts, then validation AP; no holdout selection",
            "selection_limitations":"Ranking by validation AP only; alert-budget constraints require separate acceptance. Reused holdout is exploratory."}

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",type=Path)
    p.add_argument("--provenance",required=True,choices=["synthetic","authorized_research"])
    args=p.parse_args()
    with args.csv.open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    print(json.dumps(benchmark(raw,provenance=args.provenance),indent=2,sort_keys=True,allow_nan=False))
