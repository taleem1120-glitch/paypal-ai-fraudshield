"""Compare candidate and baseline on the same externally labeled records.

Usage: python scripts/benchmark_fraud.py holdout.csv
CSV header: currency,verified_fraud,candidate,baseline
Labels: true/false. Decisions: true/false/abstain.
Use authorized, deidentified, temporally held-out data only.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evaluation import evaluate_labeled_predictions


def parse_value(value, *, allow_abstain=False):
    values = {"true": True, "false": False}
    if allow_abstain:
        values["abstain"] = None
    if value not in values:
        raise ValueError("Invalid label or decision.")
    return values[value]


def compare(rows):
    candidate, baseline = [], []
    for row in rows:
        if set(row) != {"currency", "verified_fraud", "candidate", "baseline"}:
            raise ValueError("Unexpected CSV fields.")
        currency = row["currency"]
        label = parse_value(row["verified_fraud"])
        candidate.append((currency, label, parse_value(row["candidate"], allow_abstain=True)))
        baseline.append((currency, label, parse_value(row["baseline"], allow_abstain=True)))
    a = evaluate_labeled_predictions(candidate)
    b = evaluate_labeled_predictions(baseline)
    metrics = ("coverage", "precision", "recall_all_fraud", "false_positive_rate_decided", "f1_decided")
    def delta(x, y):
        return {k: None if x[k] is None or y[k] is None else x[k]-y[k] for k in metrics}
    payload = {"schema": "fraudshield.paired-benchmark.v1",
               "candidate": a, "baseline": b,
               "delta_candidate_minus_baseline": {
                   "overall": delta(a["overall"], b["overall"]),
                   "by_currency": {k: delta(v, b["by_currency"][k]) for k,v in a["by_currency"].items()}},
               "limitations": "Labels and holdout independence must be verified externally; no confidence intervals or causal claims."}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {"payload": payload, "sha256": hashlib.sha256(canonical.encode()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("holdout", type=Path)
    args = parser.parse_args()
    try:
        with args.holdout.open(encoding="utf-8", newline="") as source:
            reader = csv.DictReader(source)
            expected = {"currency", "verified_fraud", "candidate", "baseline"}
            if not reader.fieldnames or len(reader.fieldnames) != 4 or set(reader.fieldnames) != expected:
                raise ValueError("Unexpected CSV header.")
            result = compare(reader)
    except (OSError, ValueError, csv.Error):
        parser.exit(2, "Benchmark input rejected. Check schema and values.\n")
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
