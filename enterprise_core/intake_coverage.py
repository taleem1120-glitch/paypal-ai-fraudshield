"""Count intake coverage without labels, identifiers or decisions about payments.

Input: local JSONL of minimized transaction objects. Output: aggregate counts only.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from pydantic import ValidationError

from .transaction_policy import TransactionInput, assess
from .holdout_evaluation import MAX_BYTES


def coverage(rows):
    counts = Counter()
    for row in rows:
        try:
            tx = TransactionInput.model_validate(row)
        except ValidationError as error:
            fields = {tuple(issue["loc"]) for issue in error.errors(include_input=False)}
            if fields == {("currency",)}:
                counts["invalid_currency_format"] += 1
            else:
                counts["invalid_transaction"] += 1
            continue
        decision = assess(tx)
        if decision["rule_score"] is not None:
            counts["scored"] += 1
        elif tx.currency != "USD":
            counts["unsupported_currency"] += 1
        else:
            counts["missing_indicators"] += 1
    if not counts:
        raise ValueError("Empty input")
    return {"total": sum(counts.values()), "scored": counts["scored"],
            "outcomes": dict(sorted(counts.items()))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jsonl", type=Path)
    args = parser.parse_args()
    try:
        with args.jsonl.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Dataset too large")
        result = coverage(json.loads(line) for line in raw.splitlines())
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError):
        parser.exit(2, "Input unreadable, empty, malformed or too large.\n")
