"""Research-only learning on the manual-usd-v1 input contract; never deploy from here."""
import argparse
import csv
import io
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler, PolynomialFeatures

from risk_evaluation import FIELDS, load, instant, wilson
from risk_intelligence import Scenario, explain


def parse(raw):
    # Reuse strict original schema, timestamp, amount, currency and identifier checks.
    validated = load(raw)
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
    if len(rows) != len(validated):
        raise ValueError("parser disagreement")
    x = []
    for row, v in zip(rows, validated):
        if v[3] is None:
            x.append(None)
        else:
            x.append([math.log1p(float(row["amount"])), *[int(row[k]) for k in FIELDS[6:9]]])
    return validated, x


def partition(rows, features, train_until, validation_until, as_of):
    if not train_until < validation_until < as_of:
        raise ValueError("nonchronological cutoffs")
    groups = []
    for start, stop in ((None, train_until), (train_until, validation_until), (validation_until, as_of)):
        ids = [i for i, v in enumerate(rows)
               if (start is None or v[0] >= start) and v[0] < stop and v[1] <= stop]
        scored = [i for i in ids if features[i] is not None]
        yy = np.array([rows[i][2] for i in scored], dtype=int)
        if min(int(yy.sum()), int(len(yy)-yy.sum())) < 30:
            raise ValueError("at least 30 mature labeled examples per class on scored support")
        groups.append((np.array([features[i] for i in scored]), yy,
                       np.array([rows[i][3] for i in scored]), len(ids),
                       sum(rows[i][2] for i in ids)))
    return groups


def metrics(group, scores, threshold):
    _, y, _, total, positives = group
    p = scores >= threshold
    tp = int(np.sum(p & (y == 1)))
    fp = int(np.sum(p & (y == 0)))
    fn = int(np.sum(~p & (y == 1)))
    tn = int(np.sum(~p & (y == 0)))
    return dict(threshold=float(threshold), rows=total, scored=len(y), positives=positives,
                tp=tp, fp=fp, fn=fn, tn=tn, coverage=len(y)/total,
                precision=tp/(tp+fp) if tp+fp else 0.,
                recall=tp/positives, fpr=fp/(fp+tn),
                average_precision=float(average_precision_score(y, scores)),
                precision_wilson95=wilson(tp,tp+fp),
                recall_wilson95=wilson(tp,positives))


def evaluate(raw, cutoffs):
    rows, features = parse(raw)
    tr, va, te = partition(rows, features, *map(instant, cutoffs))
    base_v = metrics(va, va[2], 60)
    base_t = metrics(te, te[2], 60)
    candidates = {
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=1000)),
        "quadratic_interactions": make_pipeline(PolynomialFeatures(2,include_bias=False),
                    StandardScaler(), LogisticRegression(C=.3,max_iter=1000)),
        "monotone_hgb": HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=7,
                    min_samples_leaf=100,l2_regularization=5,
                    monotonic_cst=[1,1,1,1],early_stopping=False,random_state=42),
        "flexible_amount_hgb": HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=15,
                    min_samples_leaf=75,l2_regularization=5,
                    monotonic_cst=[0,1,1,1],early_stopping=False,random_state=42),
    }
    # Exact distinct-score sweep instead of a coarse quantile grid.
    # Choose only on validation; all four models are prespecified.
    eligible = []
    diagnostics = {}
    for name, model in candidates.items():
        model.fit(tr[0],tr[1])
        sv=model.predict_proba(va[0])[:,1]
        order=np.argsort(-sv,kind="stable")
        ss,ys=sv[order],va[1][order]
        ends=np.flatnonzero(np.r_[ss[:-1]!=ss[1:],True])
        tp=np.cumsum(ys)[ends]
        fp=ends+1-tp
        rec=tp/va[4]
        pre=tp/(tp+fp)
        fpr=fp/(len(ys)-ys.sum())
        ok=(rec>=base_v["recall"]+.01)&(pre>=base_v["precision"]+.01)&(fpr<=base_v["fpr"])
        indices=np.flatnonzero(ok)
        cap=np.flatnonzero(fpr<=base_v["fpr"])
        best_cap=max(cap,key=lambda i:(rec[i],pre[i],-fpr[i])) if len(cap) else None
        diagnostics[name]=dict(validation_ap=float(average_precision_score(va[1],sv)),
                               feasible_thresholds=len(indices),
                               best_recall_under_baseline_fpr=metrics(va,sv,ss[ends[best_cap]]) if best_cap is not None else None)
        if len(indices):
            i=max(indices,key=lambda i:(pre[i],rec[i],-fpr[i]))
            m=metrics(va,sv,ss[ends[i]])
            eligible.append((m["precision"],m["recall"],name,model,m))
    result = dict(schema="fex.compatible.research.v1", cutoffs=cutoffs,
                  partitions=[dict(rows=g[3],scored=len(g[1]),positives=g[4]) for g in (tr,va,te)],
                  baseline_validation=base_v, baseline_test=base_t, candidates=diagnostics,
                  chosen=None, holdout_gate="NO_CANDIDATE", dataset_sha256=__import__("hashlib").sha256(raw).hexdigest())
    if eligible:
        _,_,name,model,m = max(eligible,key=lambda v:v[:2])
        test = metrics(te,model.predict_proba(te[0])[:,1],m["threshold"])
        gate = (test["recall"] >= base_t["recall"]+.01 and
                test["precision"] >= base_t["precision"]+.01 and test["fpr"] <= base_t["fpr"])
        result.update(chosen=dict(name=name,validation=m,test=test),
                      holdout_gate="PASS_DESCRIPTIVE" if gate else "FAIL")
    return result


def simulation(seed=904713):
    # Explicit simulated observations: independent RNG draws; fraud subtype and
    # latent risk induce overlapping distributions rather than labels from rule scores.
    # Separate temporal regime for drift; some legitimate cross-border/high-value users.
    rng = np.random.default_rng(seed)
    origin = datetime(2026,1,1,tzinfo=timezone.utc)
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(FIELDS)
    for month in range(9):
        n=12000
        drift=month>=6
        y=rng.random(n)<(.018 if not drift else .022)
        kind=rng.integers(0,3,n)
        amount=rng.lognormal(4.25,1.15,n)
        # Two common fraud modes are low/mid-value; another is high value.
        amount[y & (kind==0)]=rng.lognormal(3.6,.65,int(np.sum(y & (kind==0))))
        amount[y & (kind==1)]=rng.lognormal(5.5,1.,int(np.sum(y & (kind==1))))
        amount[y & (kind==2)]=rng.lognormal(7.25,.9,int(np.sum(y & (kind==2))))
        geo=rng.random(n)<np.where(y,.46 if drift else .52,.11 if drift else .09)
        new=rng.random(n)<np.where(y,.42 if drift else .49,.11)
        unusual=rng.random(n)<np.where(y,.73 if drift else .82,.045 if drift else .035)
        for j in range(n):
            t=origin+timedelta(days=30*month,seconds=j*180)
            available=t+timedelta(days=int(rng.integers(1,12) if y[j] else rng.integers(1,5)))
            flags=[str(int(v)) for v in (geo[j],new[j],unusual[j])]
            if rng.random()<.015:
                flags[int(rng.integers(0,3))]=""
            writer.writerow([f"sim-{month}-{j}",t.isoformat(),t.isoformat(),available.isoformat(),
                             f"{amount[j]:.2f}","USD" if rng.random()>.01 else "EUR",*flags,int(y[j])])
    return out.getvalue().encode()


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--csv",type=Path)
    p.add_argument("--cutoffs",nargs=3)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if a.csv:
        if not a.cutoffs:
            p.error("external data requires explicit cutoffs")
        with a.csv.open("rb") as source:
            raw=source.read(50*1024*1024+1)
        cutoffs=a.cutoffs
    else:
        # Preserve the original development cohort, discard its previously observed
        # test cohort and use a separately generated, sealed-by-seed later cohort.
        boundary=instant("2026-06-30T00:00:00Z")
        buf=io.StringIO(newline="")
        wr=csv.writer(buf)
        wr.writerow(FIELDS)
        for seed, keep_later in ((904713,False),(1770493,True)):
            for row in csv.reader(io.StringIO(simulation(seed).decode())):
                if row[0]=="transaction_id":
                    continue
                if (instant(row[1])>=boundary)==keep_later:
                    row[0]=("fresh-" if keep_later else "development-")+row[0]
                    wr.writerow(row)
        raw=buf.getvalue().encode()
        cutoffs=["2026-05-01T00:00:00Z","2026-06-30T00:00:00Z","2026-10-01T00:00:00Z"]
    report=evaluate(raw,cutoffs)
    report["provenance"]="user-supplied, unverified" if a.csv else "synthetic simulated 2026 scenario, not bank records"
    report["limits"]=["No actual fraud or production improvement claim.",
                       "Second experiment uses a new simulated holdout seed; still the same simulation family.",
                       "No model weights, raw transactions or customer identifiers retained.",
                       "Fixed synthetic scenario is not independent external validation.",
                       "Observed label timing simulated for synthetic case; supplied for external case.",
                       "Descriptive intervals do not account for clustering or temporal drift."]
    a.out.parent.mkdir(parents=True,exist_ok=True)
    payload=json.dumps(report,indent=2,allow_nan=False)
    a.out.write_text(payload+"\n")
    print("COMPATIBLE_BENCHMARK "+json.dumps(report,allow_nan=False),flush=True)

if __name__=="__main__":
    main()
