"""Shared offline-safe transaction input and manual risk policy."""
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from risk_intelligence import Scenario, explain


class TransactionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    amount: str = Field(pattern=r"^(0|[1-9][0-9]{0,8})(\.[0-9]{1,2})?$")
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    country_mismatch: StrictBool | None = None
    new_account: StrictBool | None = None
    unusual_activity: StrictBool | None = None


def assess(tx):
    flags = (tx.country_mismatch, tx.new_account, tx.unusual_activity)
    result = {"policy": "manual-usd-v1", "input_source": "caller",
              "rule_score": None, "risk_band": "abstain", "reason_codes": []}
    if tx.currency != "USD":
        result["reason_codes"].append("unsupported_currency")
    if None in flags:
        result["reason_codes"].append("missing_indicators")
    if not result["reason_codes"]:
        scored = explain(Scenario("intake", tx.amount, *flags))
        result.update({key: scored[key] for key in ("rule_score", "risk_band", "reason_codes")})
    return result


def preview_assessment(tx):
    """Explain the range of possible USD rule scores while indicators are unknown."""
    result = assess(tx)
    bounds = None
    if tx.currency == "USD":
        flags = (tx.country_mismatch, tx.new_account, tx.unusual_activity)
        def score_with(missing):
            completed = tuple(missing if flag is None else flag for flag in flags)
            return explain(Scenario("preview", tx.amount, *completed))["rule_score"]
        bounds = {"minimum": score_with(False), "maximum": score_with(True)}
    return {**result, "possible_rule_scores": bounds}
