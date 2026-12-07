"""Exploratory paired cluster bootstrap; not independent validation."""
import random
from math import ceil, floor

MIN_GROUPS = 20
MIN_CLASS_GROUPS = 10
REPLICATES = 1000
MAX_DRAWS = 2_000_000
SEED = 20261207


def _interval(values):
    if len(values) < ceil(REPLICATES * .95):
        return None
    values.sort()
    last = len(values) - 1
    return [values[floor(last * .025)], values[ceil(last * .975)]]


def paired_group_uncertainty(groups):
    """groups maps opaque IDs to (label, policy flag, baseline flag) rows.

    Flags may abstain (None); both policies use identical coverage. Report
    differences in all-fraud alert recall and all-legitimate false-alert rate.
    Resample whole groups with replacement, using the same draw for both arms.
    No group IDs or individual predictions are returned.
    """
    counts = []
    for key in sorted(groups):
        fraud = legitimate = delta_tp = delta_fp = 0
        for label, policy, baseline in groups[key]:
            if (type(label) is not bool or
                    any(flag is not None and type(flag) is not bool
                        for flag in (policy, baseline)) or
                    (policy is None) != (baseline is None)):
                raise ValueError("Invalid paired prediction")
            delta = int(policy is True) - int(baseline is True)
            if label:
                fraud += 1
                delta_tp += delta
            else:
                legitimate += 1
                delta_fp += delta
        if not fraud + legitimate:
            raise ValueError("Empty group")
        counts.append((fraud, legitimate, delta_tp, delta_fp))
    n = len(counts)
    fraud_groups = sum(row[0] > 0 for row in counts)
    legitimate_groups = sum(row[1] > 0 for row in counts)
    out = {"method": "paired_cluster_percentile_bootstrap_v1",
           "independence_assumption": "between_declared_groups_not_verified",
           "groups": n, "fraud_groups": fraud_groups,
           "legitimate_groups": legitimate_groups, "seed": SEED,
           "replicates": 0, "recall_difference_interval": None,
           "false_alert_rate_difference_interval": None}
    if n < MIN_GROUPS or n * REPLICATES > MAX_DRAWS:
        out["status"] = "insufficient_groups" if n < MIN_GROUPS else "work_limit"
        return out
    rng = random.Random(SEED)
    recall, false_alert = [], []
    for _ in range(REPLICATES):
        f = l = dt = df = 0
        for _ in range(n):
            a, b, c, d = counts[rng.randrange(n)]
            f += a
            l += b
            dt += c
            df += d
        if f:
            recall.append(dt / f)
        if l:
            false_alert.append(df / l)
    out.update(status="exploratory", replicates=REPLICATES,
               recall_difference_interval=_interval(recall) if fraud_groups >= MIN_CLASS_GROUPS else None,
               false_alert_rate_difference_interval=_interval(false_alert) if legitimate_groups >= MIN_CLASS_GROUPS else None)
    return out
