"""Research-only robust training and frozen threshold validation; synthetic only."""
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from research.behavioral_risk_benchmark import simulate, SEED, START, CUTS, metrics, thresholds
from research.behavioral_stress import data, indexes

MODES = ("original", "missing_device", "noisy_flags", "combined")
FRESH = 1207202681
FLOOR = .95

def choose_robust(y, scores, references):
    """Exact common threshold search, respecting ties and every validation mode."""
    if not scores or set(scores) != set(references):
        raise ValueError("inconsistent validation scenarios")
    if set(np.unique(y)) != {0, 1}:
        raise ValueError("both classes required")
    if any(s.shape != y.shape or not np.isfinite(s).all() for s in scores.values()):
        raise ValueError("invalid validation scores")
    grid = np.unique(np.concatenate(list(scores.values())))
    feasible = np.ones(len(grid), dtype=bool)
    worst = np.ones(len(grid))
    for name, s in scores.items():
        order = np.argsort(s, kind="stable")
        pos = np.r_[0, np.cumsum(y[order])]
        left = np.searchsorted(s[order], grid, side="left")
        tp = pos[-1] - pos[left]
        fp = len(s) - left - tp
        precision = np.divide(tp, tp+fp, out=np.zeros(len(grid)), where=(tp+fp)>0)
        recall = tp/pos[-1]
        fpr = fp/(len(y)-pos[-1])
        ref = references[name]
        feasible &= (precision >= FLOOR) & (recall >= ref["recall"]+.01) & (fpr <= ref["fpr"])
        worst = np.minimum(worst, recall)
    ix = np.flatnonzero(feasible)
    if not len(ix):
        return None
    # Deterministic tie-break: higher threshold means fewer alerts.
    best = max(ix, key=lambda i: (worst[i], grid[i]))
    return {"threshold": float(grid[best]), "worst_recall": float(worst[best]),
            "scenarios": {name: metrics(y, s, grid[best]) for name, s in scores.items()}}

def classifier():
    return HistGradientBoostingClassifier(max_iter=100, max_leaf_nodes=15,
        min_samples_leaf=80, l2_regularization=5, early_stopping=False, random_state=42)

def main():
    dev = [r for r in simulate(SEED) if r[0].occurred < CUTS[1]]
    y = np.array([r[1] for r in dev])
    tr, va = indexes(dev, START, CUTS[0]), indexes(dev, CUTS[0], CUTS[1])
    d = {m: data(dev, m) for m in MODES}
    refs = {m: metrics(y[va], d[m][1][va], 60) for m in MODES}
    plain = classifier()
    plain.fit(d["original"][0][tr], y[tr])
    original, _ = thresholds(y[va], plain.predict_proba(d["original"][0][va])[:,1], refs["original"])
    if original is None:
        raise ValueError("frozen comparator not reproduced")
    robust = classifier()
    robust.fit(np.concatenate([d[m][0][tr] for m in MODES]), np.tile(y[tr], len(MODES)))
    models = {"plain": plain, "augmented": robust}
    diagnostics = {}
    for name, model in models.items():
        scores = {m: model.predict_proba(d[m][0][va])[:,1] for m in MODES}
        diagnostics[name] = choose_robust(y[va], scores, refs)
    eligible = [(v["worst_recall"], name, v) for name, v in diagnostics.items() if v]
    report = {"provenance": "synthetic only", "validation": diagnostics,
              "validation_rule": refs, "floor": FLOOR, "fresh_seed": FRESH,
              "gate": "NO_CANDIDATE", "holdout": None,
              "limits": ["Synthetic noise assumptions only; no measured financial fraud efficacy.",
                         "Training augmentation uses only development histories and mature training labels.",
                         "One threshold selected across validation scenarios; no holdout retuning.",
                         "Same holdout accounts across perturbations, not independent real-world samples.",
                         "No production model or deployment."]}
    if eligible:
        _, name, selected = max(eligible, key=lambda item: (item[0], item[1]))
        test = simulate(FRESH)
        ty = np.array([r[1] for r in test])
        te = indexes(test, CUTS[1], CUTS[2])
        hold = {}
        for m in MODES:
            x, rule = data(test, m)
            old = metrics(ty[te], plain.predict_proba(x[te])[:,1], original["threshold"])
            new = metrics(ty[te], models[name].predict_proba(x[te])[:,1], selected["threshold"])
            base = metrics(ty[te], rule[te], 60)
            hold[m] = {"frozen_comparator": old, "candidate": new, "rule": base}
        report.update(selected=name, threshold=selected["threshold"], test_rows=len(te),
                      test_fraud=int(ty[te].sum()), holdout=hold,
                      gate="PASS_DESCRIPTIVE" if all(
                          v["candidate"]["precision"]>=FLOOR and
                          v["candidate"]["recall"]>=v["rule"]["recall"]+.01 and
                          v["candidate"]["fpr"]<=v["rule"]["fpr"] and
                          v["candidate"]["recall"]>=v["frozen_comparator"]["recall"] and
                          v["candidate"]["fpr"]<=v["frozen_comparator"]["fpr"]
                          for v in hold.values()) else "FAIL")
    out = Path(sys.argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print("ROBUST_BENCHMARK "+json.dumps(report, allow_nan=False), flush=True)

if __name__ == "__main__":
    main()
