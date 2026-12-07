"""Offline integration benchmark on the pinned synthetic-fraud-100 CSV.

Run from the repository root using python -m scripts.benchmark_external_card_signals FILE.
Only the public author's test split is evaluated. No production model is installed.
"""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from enterprise_core.transaction_policy import TransactionInput, assess

DATA_SHA256 = "f58c474e9aef1b0b02df9da2b78dccc62f99371daca1f73a8d5bb63f3793d3ab"
FEATURES = ("amount", "distance_from_home_km", "is_foreign", "new_device", "txns_last_24h")


def features(rows):
    return [[float(row[field]) for field in FEATURES] for row in rows]


def outcomes(rows, routes):
    counts = Counter((route, int(row["is_fraud"])) for row, route in zip(rows, routes, strict=True))
    return {
        "fraud_alerted": counts["alert", 1], "false_alerts": counts["alert", 0],
        "fraud_manual_only": counts["manual", 1], "legitimate_manual_only": counts["manual", 0],
        "fraud_outside_queue": counts["outside", 1],
        "total_queued": sum(count for (route, _), count in counts.items() if route != "outside"),
        "total": len(rows),
    }


def benchmark(path):
    with path.open("rb") as source:
        raw = source.read(64 * 1024)
        if source.read(1) or hashlib.sha256(raw).hexdigest() != DATA_SHA256:
            raise ValueError("Expected the documented dataset revision and byte digest")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf8"))))
    train = [row for row in rows if row["split"] == "train"]
    test = [row for row in rows if row["split"] == "test"]
    model = make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=1000))
    model.fit(features(train), [int(row["is_fraud"]) for row in train])
    probabilities = model.predict_proba(features(test))[:, 1]
    candidate = ["alert" if p >= .9 else "manual" if p >= .5 else "outside" for p in probabilities]

    current = []
    for row in test:
        # Only amount and currency map without a site-specific interpretation.
        # A first-seen device does not establish the age of the account.
        result = assess(TransactionInput(amount=row["amount"], currency="USD"))
        band = result["risk_band"]
        current.append({"high": "alert", "medium": "manual", "abstain": "manual",
                        "low_indicated": "outside"}[band])
    return {"dataset_sha256": DATA_SHA256, "provenance": "external_synthetic",
            "training_rows": len(train), "test_rows": len(test),
            "enterprise_policy": outcomes(test, current),
            "research_candidate": outcomes(test, candidate)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    try:
        print(json.dumps(benchmark(parser.parse_args().csv), indent=2))
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
