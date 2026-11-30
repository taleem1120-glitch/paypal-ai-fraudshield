"""Offline, synthetic-only model diagnostics; not a validated fraud benchmark."""
from dataclasses import dataclass
from math import sqrt


@dataclass(frozen=True)
class EvaluationSummary:
    total: int
    flagged: int
    anomaly_rate: float
    average_rule_score: float
    agreement_rate: float


def evaluate_synthetic_cases(model, cases):
    """Evaluate predefined scenarios without sending data to PayPal or storing PII.

    Each case is (amount, currency, country_mismatch, new_account,
    unusual_activity). This reports agreement between two heuristics, NOT
    fraud accuracy. No ground-truth fraud labels exist here.
    """
    from scoring import score_transaction

    results = []
    for case in cases:
        if len(case) != 5:
            raise ValueError("Each scenario must have five fields.")
        score, _, anomaly, decision = score_transaction(model, *case)
        results.append({"rule_score": score, "anomaly": anomaly,
                        "decision_score": decision, "rule_flag": score >= 60})
    if not results:
        raise ValueError("At least one synthetic scenario is required.")
    total = len(results)
    flagged = sum(item["anomaly"] for item in results)
    agreements = sum(item["rule_flag"] == item["anomaly"] for item in results)
    return EvaluationSummary(
        total=total,
        flagged=flagged,
        anomaly_rate=flagged / total,
        average_rule_score=sum(item["rule_score"] for item in results) / total,
        agreement_rate=agreements / total,
    )


def demonstration_cases():
    """Hand-picked examples; deliberately NOT random, representative, or real fraud data."""
    return [
        (1.0, "USD", False, False, False),
        (100.0, "USD", False, True, True),
        (1001.0, "USD", True, True, True),
        (25.0, "USD", True, False, False),
        (850.0, "USD", False, False, True),
        (2000.0, "USD", False, True, False),
    ]


def evaluate_labeled_predictions(samples):
    """Evaluate held-out, externally labeled decisions; never infer labels from scores.

    Each record is (currency, verified_fraud: bool, flagged: bool | None).
    None denotes abstention. Metrics are conditional on non-abstained records;
    coverage and class-specific abstentions are reported separately.
    No training, network requests, or customer identifiers are involved.
    """
    groups = {}
    for currency, label, prediction in samples:
        if not isinstance(currency, str) or len(currency) != 3 or not currency.isascii() or not currency.isalpha() or currency != currency.upper():
            raise ValueError("Currency must be an uppercase three-letter code.")
        if type(label) is not bool or (prediction is not None and type(prediction) is not bool):
            raise ValueError("Verified labels and decisions must be boolean; decisions may abstain.")
        counts = groups.setdefault(currency, dict(tp=0, fp=0, tn=0, fn=0,
                                                   abstained_fraud=0, abstained_legitimate=0))
        key = ("abstained_fraud" if label else "abstained_legitimate") if prediction is None else (
            ("tp" if label else "fp") if prediction else ("fn" if label else "tn"))
        counts[key] += 1
    if not groups:
        raise ValueError("At least one labeled prediction is required.")

    def ratio(n, d):
        return n / d if d else None

    def wilson(n, d):
        if not d:
            return None
        z = 1.959963984540054
        p = n / d
        denominator = 1 + z*z/d
        center = (p + z*z/(2*d))/denominator
        margin = z*sqrt(p*(1-p)/d + z*z/(4*d*d))/denominator
        return [max(0.0, center-margin), min(1.0, center+margin)]

    def summarize(c):
        tp, fp, tn, fn = (c[k] for k in ("tp", "fp", "tn", "fn"))
        decided = tp + fp + tn + fn
        total = sum(c.values())
        return {**c, "total": total, "coverage": ratio(decided, total),
                "precision": ratio(tp, tp + fp), "recall_decided": ratio(tp, tp + fn),
                "recall_all_fraud": ratio(tp, tp + fn + c["abstained_fraud"]),
                "false_positive_rate_decided": ratio(fp, fp + tn),
                "f1_decided": ratio(2 * tp, 2 * tp + fp + fn),
                "false_positive_rate_all_legitimate": ratio(fp, fp + tn + c["abstained_legitimate"]),
                "fraud_coverage": ratio(tp + fn, tp + fn + c["abstained_fraud"]),
                "legitimate_coverage": ratio(fp + tn, fp + tn + c["abstained_legitimate"]),
                "wilson_95": {"precision": wilson(tp, tp + fp),
                              "recall_all_fraud": wilson(tp, tp + fn + c["abstained_fraud"]),
                              "false_positive_rate_decided": wilson(fp, fp + tn),
                              "coverage": wilson(decided, total)}}
    overall = {key: sum(c[key] for c in groups.values()) for key in next(iter(groups.values()))}
    return {"overall": summarize(overall),
            "by_currency": {key: summarize(groups[key]) for key in sorted(groups)}}
