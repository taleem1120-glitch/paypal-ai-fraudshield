"""Offline, chronological evaluation of the existing manual-usd-v1 policy.

No network, model training, PII, or production database access. Metrics on a
supplied CSV are descriptive; the provenance and representativeness of labels
must be established separately. Missing flags and non-USD rows abstain.
"""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re

from risk_intelligence import Scenario, explain

FIELDS = ("transaction_id", "occurred_at", "features_as_of", "label_available_at",
          "amount", "currency", "country_mismatch", "new_account",
          "unusual_activity", "fraud_label")
AMOUNT = re.compile(r"(0|[1-9][0-9]{0,8})(\.[0-9]{1,2})?\Z")
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")
MAX_BYTES = 50 * 1024 * 1024
MAX_ROWS = 250000


def instant(value):
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError("timestamps require an explicit UTC offset")
    return t.astimezone(timezone.utc)


def flag(value):
    if value == "":
        return None
    if value not in ("0", "1"):
        raise ValueError("flags must be 0, 1 or empty")
    return value == "1"


def load(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("dataset exceeds size limit")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if tuple(reader.fieldnames or ()) != FIELDS:
        raise ValueError("unexpected CSV schema")
    rows, ids = [], set()
    for i, row in enumerate(reader, 2):
        try:
            if len(rows) >= MAX_ROWS or None in row or None in row.values():
                raise ValueError("invalid row shape or row limit")
            ident = row["transaction_id"]
            if not IDENTIFIER.fullmatch(ident) or ident in ids:
                raise ValueError("invalid or duplicate transaction identifier")
            occurred = instant(row["occurred_at"])
            features = instant(row["features_as_of"])
            available = instant(row["label_available_at"])
            if not features <= occurred <= available:
                raise ValueError("feature or label timestamp order violation")
            if not AMOUNT.fullmatch(row["amount"]) or not re.fullmatch("[A-Z]{3}", row["currency"]):
                raise ValueError("invalid amount or currency")
            if row["fraud_label"] not in ("0", "1"):
                raise ValueError("label must be 0 or 1")
            flags = tuple(flag(row[k]) for k in FIELDS[6:9])
            score = None
            baseline = None
            if row["currency"] == "USD":
                # Exact same amount threshold as the deployed rule engine.
                baseline = explain(Scenario("benchmark", row["amount"]))["rule_score"]
                if None not in flags:
                    score = explain(Scenario("benchmark", row["amount"], *flags))["rule_score"]
            ids.add(ident)
            rows.append((occurred, available, int(row["fraud_label"]), score, baseline))
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError(f"invalid dataset row {i}: {error}") from None
    return rows


def ratio(n, d):
    return n / d if d else None


def wilson(n, d):
    if not d:
        return None
    z = 1.959963984540054
    p = n / d
    den = 1 + z*z/d
    center = (p + z*z/(2*d))/den
    radius = z*math.sqrt(p*(1-p)/d+z*z/(4*d*d))/den
    return [max(0., center-radius), min(1., center+radius)]


def average_precision(pairs):
    positives = sum(y for y, _ in pairs)
    if not positives or positives == len(pairs):
        return None
    groups = {}
    for y, s in pairs:
        a, b = groups.get(s, (0, 0))
        groups[s] = (a+y, b+1)
    tp = seen = 0
    ap = 0.
    for s in sorted(groups, reverse=True):
        a, b = groups[s]
        tp += a
        seen += b
        ap += a / positives * tp / seen
    return ap


def metrics(rows, threshold, column=3, common_support=False):
    pairs = [(r[2], r[column]) for r in rows
             if r[column] is not None and (not common_support or r[3] is not None)]
    tp = sum(y == 1 and s >= threshold for y, s in pairs)
    fp = sum(y == 0 and s >= threshold for y, s in pairs)
    fn = sum(y == 1 and s < threshold for y, s in pairs)
    tn = sum(y == 0 and s < threshold for y, s in pairs)
    positives = sum(r[2] for r in rows)
    negatives = len(rows)-positives
    return {"threshold": threshold, "rows": len(rows), "fraud": positives,
            "legitimate": negatives, "scored": len(pairs),
            "abstained": len(rows)-len(pairs), "coverage": ratio(len(pairs), len(rows)),
            "fraud_coverage": ratio(tp+fn, positives), "legitimate_coverage": ratio(fp+tn, negatives),
            "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": ratio(tp,tp+fp), "recall_scored": ratio(tp,tp+fn),
            "recall_all_including_abstentions": ratio(tp,positives),
            "fpr_scored": ratio(fp,fp+tn), "average_precision_scored": average_precision(pairs),
            "precision_wilson95": wilson(tp,tp+fp), "recall_scored_wilson95": wilson(tp,tp+fn),
            "fpr_scored_wilson95": wilson(fp,fp+tn)}


def require_classes(rows, name, minimum):
    pos = sum(r[2] for r in rows)
    neg = len(rows)-pos
    scored = [r for r in rows if r[3] is not None]
    spos = sum(r[2] for r in scored)
    if min(pos, neg, spos, len(scored)-spos) < minimum:
        raise ValueError(f"{name}: insufficient labeled examples per class on common support")


def evaluate(raw, cutoff, as_of, min_recall=0.8, min_per_class=30):
    cutoff, as_of = instant(cutoff), instant(as_of)
    if not cutoff < as_of or not 0 < min_recall <= 1 or min_per_class < 1:
        raise ValueError("invalid benchmark configuration")
    rows = load(raw)
    calibration = [r for r in rows if r[0] < cutoff and r[1] <= cutoff]
    holdout = [r for r in rows if cutoff <= r[0] <= as_of and r[1] <= as_of]
    require_classes(calibration, "calibration", min_per_class)
    require_classes(holdout, "holdout", min_per_class)
    thresholds = sorted({100} | {r[3] for r in calibration if r[3] is not None and r[3] > 0})
    candidates = [metrics(calibration, t) for t in thresholds]
    eligible = [m for m in candidates if m["recall_all_including_abstentions"] >= min_recall]
    chosen = min(eligible, key=lambda m: (m["fpr_scored"], -m["recall_all_including_abstentions"], -m["threshold"])) if eligible else None
    return {"schema": "fraudshield.offline-evaluation.v1", "dataset_sha256": sha256(raw).hexdigest(),
            "cutoff": cutoff.isoformat(), "as_of": as_of.isoformat(), "input_rows": len(rows),
            "excluded_late_or_future_labels": len(rows)-len(calibration)-len(holdout),
            "minimum_examples_per_class": min_per_class, "minimum_calibration_recall": min_recall,
            "calibration_fixed_rule": metrics(calibration,60),
            "selected_threshold": chosen,
            "holdout_fixed_rule": metrics(holdout,60),
            "holdout_amount_only_common_support": metrics(holdout,25,column=4,common_support=True),
            "holdout_amount_only_all_usd": metrics(holdout,25,column=4),
            "holdout_calibrated_rule": metrics(holdout,chosen["threshold"]) if chosen else None,
            "limitations": ["Not a trained model or fraud probability.", "Average precision is stepwise PR-AUC on scored rows only.",
                            "Wilson intervals assume independent observations; repeated customers and drift may invalidate them.",
                            "Timestamp fields and label provenance are supplied by the dataset owner, not independently authenticated.",
                            "Late labels are excluded; selection bias must be investigated.", "No automatic approval or rejection decision."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--cutoff", required=True)
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--min-recall", type=float, default=.8)
    parser.add_argument("--min-per-class", type=int, default=30)
    args = parser.parse_args()
    with args.dataset.open("rb") as source:
        raw = source.read(MAX_BYTES+1)
    print(json.dumps(evaluate(raw,args.cutoff,args.as_of,args.min_recall,args.min_per_class),
                     indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
