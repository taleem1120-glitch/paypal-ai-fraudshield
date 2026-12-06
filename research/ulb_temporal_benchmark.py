"""Research-only ULB card fraud benchmark. No deployment or model serialization."""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.datasets import fetch_openml
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

FEATURES = [f"V{i}" for i in range(1, 29)] + ["Amount"]
COLS = ["Time"] + FEATURES + ["Class"]


def load():
    errors = []
    for data_id in (42397, 1597, 43627):
        try:
            data = fetch_openml(data_id=data_id, as_frame=True, parser="auto",
                                n_retries=1, delay=1)
            frame = data.frame.copy()
            frame.columns = [str(c).strip() for c in frame.columns]
            if not set(COLS).issubset(frame.columns):
                raise ValueError("missing original Time/features/label")
            frame = frame[COLS].copy()
            # OpenML version 42397 encodes the binary target as True/False.
            labels = frame.Class.astype(str).str.strip().str.lower()
            if set(labels.unique()) == {"true", "false"}:
                frame["Class"] = labels.map({"true": 1, "false": 0})
            frame = frame.apply(pd.to_numeric, errors="raise")
            if len(frame) != 284807 or set(frame.Class.unique()) != {0, 1} or frame.Class.sum() != 492:
                raise ValueError("not full original ULB class counts")
            if not np.isfinite(frame.to_numpy()).all() or (frame.Amount < 0).any():
                raise ValueError("invalid values")
            return frame, data_id
        except Exception as exc:
            errors.append(f"{data_id}: {type(exc).__name__}: {str(exc)[:250]}")
    raise RuntimeError("No verified full chronological dataset: " + "; ".join(errors))


def split(frame):
    frame = frame.sort_values("Time", kind="stable").reset_index(drop=True)
    a, b = frame.Time.iloc[int(len(frame)*.60)], frame.Time.iloc[int(len(frame)*.80)]
    # Fixed 1h embargo before both boundaries; label-arrival times are unknown.
    train = frame[frame.Time < a-3600]
    valid = frame[(frame.Time >= a) & (frame.Time < b-3600)]
    test = frame[frame.Time >= b]
    # Remove exact feature duplicates from later partitions, without using labels.
    seen = set()
    output = []
    for part in (train, valid, test):
        hashes = pd.util.hash_pandas_object(part[FEATURES], index=False)
        keep = ~hashes.isin(seen)
        seen.update(hashes.tolist())
        part = part.loc[keep]
        if part.Class.nunique() != 2:
            raise ValueError("partition lacks both classes")
        output.append(part)
    assert output[0].Time.max() < output[1].Time.min()
    assert output[1].Time.max() < output[2].Time.min()
    return output


def wilson(k, n):
    if n == 0:
        return None
    z = 1.95996398454
    p = k/n
    center = (p + z*z/(2*n))/(1+z*z/n)
    radius = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return [max(0., center-radius), min(1., center+radius)]


def operating(yv, sv, yt, st, cap):
    negatives = np.sort(sv[yv == 0])
    allowed = math.floor(cap*len(negatives))
    threshold = float(negatives[len(negatives)-allowed-1])
    pred = st > threshold
    tp = int(np.sum(pred & (yt == 1)))
    fp = int(np.sum(pred & (yt == 0)))
    fn = int(np.sum(~pred & (yt == 1)))
    tn = int(np.sum(~pred & (yt == 0)))
    return dict(validation_fpr_target=cap, threshold=threshold,
                validation_fpr=float(np.mean(sv[yv == 0] > threshold)),
                tp=tp, fp=fp, fn=fn, tn=tn,
                precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn), fpr=fp/(fp+tn),
                recall_wilson95=wilson(tp,tp+fn),
                precision_wilson95=wilson(tp,tp+fp),
                fpr_wilson95=wilson(fp,fp+tn))


def main():
    frame, data_id = load()
    digest = hashlib.sha256(frame.to_numpy(dtype="<f8").tobytes()).hexdigest()
    train, valid, test = split(frame)
    x, xv, xt = [p[FEATURES].to_numpy() for p in (train, valid, test)]
    y, yv, yt = [p.Class.to_numpy(dtype=int) for p in (train, valid, test)]
    models = {
        "amount_only": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=42)),
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=42)),
        "hist_gradient_boosting": HistGradientBoostingClassifier(max_iter=100, max_leaf_nodes=31,
                                                                  learning_rate=.1, early_stopping=False,
                                                                  random_state=42),
    }
    results = {}
    for name, model in models.items():
        ix = slice(-1, None) if name == "amount_only" else slice(None)
        model.fit(x[:, ix], y)
        sv = model.predict_proba(xv[:, ix])[:, 1]
        st = model.predict_proba(xt[:, ix])[:, 1]
        results[name] = dict(average_precision=float(average_precision_score(yt,st)),
                             roc_auc=float(roc_auc_score(yt,st)),
                             brier=float(brier_score_loss(yt,st)),
                             operating_points=[operating(yv,sv,yt,st,c) for c in (.001,.005)])
    report = dict(source="ULB / Worldline credit card fraud, September 2013",
                  source_url="https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud",
                  openml_id=data_id, canonical_numeric_matrix_sha256=digest,
                  sklearn_version=sklearn.__version__, seed=42,
                  partitions=[dict(rows=len(p),fraud=int(p.Class.sum()),
                                   time_min=float(p.Time.min()), time_max=float(p.Time.max()))
                              for p in (train,valid,test)],
                  test_prevalence=float(yt.mean()), models=results,
                  limits=["Research only; not FraudShield deployed rules or production accuracy.",
                          "PCA features supplied by source; upstream preprocessing chronology unknown.",
                          "Actual label reporting times unknown; 1h embargo is not proof of label maturity.",
                          "Two historical days, unknown card/customer identifiers and dependence; Wilson intervals descriptive, not cluster-adjusted.",
                          "Fixed chronological partitions and validation thresholds; test not used to choose settings.",
                          "No raw records or model weights retained."])
    out = Path(sys.argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print("FRAUD_BENCHMARK "+json.dumps(report, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
