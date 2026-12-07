"""Strict offline holdout intake. Verifies declared chronology, not label truth.

No group IDs, row IDs or raw evidence are included in the report.
"""
import argparse
from datetime import timedelta
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from uuid import UUID

from .holdout_evaluation import MAX_BYTES, _utc, evaluate
from .transaction_policy import TransactionInput, assess
from .group_uncertainty import paired_group_uncertainty

FIELDS = {"id", "group_id", "observed_at", "features_available_at",
          "label_finalized_at", "label", "transaction"}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _constant(value):
    raise ValueError("Nonfinite JSON value")


def _load(raw):
    return json.loads(raw, object_pairs_hook=_unique, parse_constant=_constant)


def _bounded(raw):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("Input size outside limits")


def _uuid(value):
    if not isinstance(value, str):
        raise ValueError("Expected opaque UUID")
    return UUID(value)


def evaluate_strict(raw, development_groups, *, cutoff, as_of,
                    maturity_days, provenance):
    """Check a declared complete development-group manifest and holdout JSONL.

    Groups must be consistently pseudonymized across both inputs by the data
    owner. Timestamp fields must be sourced from the original systems.
    Neither completeness nor authenticity is established by this function.
    """
    _bounded(raw)
    _bounded(development_groups)
    if type(maturity_days) is not int or not 1 <= maturity_days <= 3650:
        raise ValueError("Maturity days outside limits")
    boundary, end = _utc(cutoff), _utc(as_of)
    if end <= boundary:
        raise ValueError("As-of must follow cutoff")
    try:
        manifest = _load(development_groups)
        if not isinstance(manifest, list) or not manifest:
            raise ValueError("Expected nonempty development group list")
        dev = {_uuid(group) for group in manifest}
        if len(dev) != len(manifest):
            raise ValueError("Duplicate development group")
    except (ValueError, TypeError, RecursionError, OverflowError):
        raise ValueError("Invalid development group manifest") from None
    holdout_groups = set()
    seen = set()
    normalized = []
    paired = {}
    for number, line in enumerate(raw.splitlines(), 1):
        try:
            row = _load(line)
            if not isinstance(row, dict) or set(row) != FIELDS:
                raise ValueError("Unexpected row schema")
            identifier, group = _uuid(row["id"]), _uuid(row["group_id"])
            observed = _utc(row["observed_at"])
            available = _utc(row["features_available_at"])
            finalized = _utc(row["label_finalized_at"])
            if identifier in seen or group in dev:
                raise ValueError("Duplicate row or development group overlap")
            if not (boundary < observed <= end and available <= observed):
                raise ValueError("Non-holdout or future feature timestamp")
            if not (observed <= finalized <= end):
                raise ValueError("Label finalization outside observation window")
            if end - observed < timedelta(days=maturity_days):
                raise ValueError("Insufficient outcome maturity")
            if type(row["label"]) is not bool:
                raise ValueError("Invalid label")
            tx = TransactionInput.model_validate(row["transaction"])
            assessment = assess(tx)
            flag = None if assessment["rule_score"] is None else assessment["risk_band"] == "high"
            baseline = None if flag is None else Decimal(tx.amount) > Decimal("1000")
            paired.setdefault(str(group), []).append((row["label"], flag, baseline))
            normalized.append(json.dumps({
                "id": str(identifier), "observed_at": observed.isoformat(),
                "label": row["label"], "transaction": row["transaction"],
            }, ensure_ascii=True, allow_nan=False, separators=(",", ":")))
            seen.add(identifier)
            holdout_groups.add(group)
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
            raise ValueError(f"Invalid strict holdout row {number}") from None
    if not normalized:
        raise ValueError("Empty holdout")
    result = evaluate(("\n".join(normalized)).encode(), cutoff, provenance=provenance)
    result["normalized_dataset_sha256"] = result["dataset_sha256"]
    result["dataset_sha256"] = hashlib.sha256(raw).hexdigest()
    result["protocol"] = "declared-temporal-group-maturity-v2"
    result["row_level_wilson_assumption"] = "independent_rows_not_established"
    result["group_aware_comparison"] = paired_group_uncertainty(paired)
    result["protocol_checks"] = {
        "development_groups_sha256": hashlib.sha256(development_groups).hexdigest(),
        "development_group_count": len(dev),
        "holdout_group_count": len(holdout_groups),
        "as_of_utc": end.isoformat(),
        "maturity_days": maturity_days,
        "declared_group_overlap": 0,
        "declared_chronology_valid": True,
        "provenance_independently_verified": False,
    }
    return result


def _read(path):
    with path.open("rb") as source:
        return source.read(MAX_BYTES + 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("development_groups", type=Path)
    parser.add_argument("--cutoff", required=True)
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--maturity-days", required=True, type=int)
    parser.add_argument("--provenance", required=True,
                        choices=("synthetic", "authorized_holdout"))
    args = parser.parse_args()
    try:
        print(json.dumps(evaluate_strict(
            _read(args.dataset), _read(args.development_groups),
            cutoff=args.cutoff, as_of=args.as_of,
            maturity_days=args.maturity_days, provenance=args.provenance,
        ), sort_keys=True, indent=2))
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        parser.exit(2, "Strict holdout rejected; check schema, chronology and limits.\n")
