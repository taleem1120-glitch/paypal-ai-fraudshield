"""Offline validation of prospective FEX studies. No personal data or fabricated results."""
import argparse
import csv
import json
import math
import random
import statistics
from collections import defaultdict, Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "docs" / "validation"
MAX_BYTES = 2_000_000
MAX_ROWS = 10_000
METRICS = ("completed", "correct_disposition", "original_digest_match",
           "correct_actor_attribution", "receipt_linked", "report_verified")
CRITERIA = ("technology", "design", "impact", "innovation", "presentation")

def read_rows(path, kind):
    with (TEMPLATES / (kind+"-template.csv")).open(encoding="utf-8",newline="") as f:
        expected = next(csv.reader(f))
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("input exceeds limit")
    with path.open(encoding="utf-8",newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != expected:
            raise ValueError("unexpected CSV schema")
        rows = []
        for row in reader:
            if len(rows)>=MAX_ROWS or None in row or any(v is None or len(v)>4096 for v in row.values()):
                raise ValueError("invalid or excessive CSV rows")
            rows.append(row)
    return rows

def flag(row, key):
    value = row[key]
    if value not in ("0", "1"):
        raise ValueError("flags must be 0 or 1")
    return value == "1"

def required(row, *fields):
    if any(not row[k].strip() for k in fields):
        raise ValueError("missing required field")

def positive(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise ValueError("invalid duration")
    return number

def interval(values, n=5000):
    rng = random.Random(20261207)
    results = sorted(statistics.median(rng.choices(values,k=len(values))) for _ in range(n))
    return [results[int(.025*n)],results[int(.975*n)-1]]

def workflow(rows):
    groups=defaultdict(lambda:defaultdict(dict))
    for row in rows:
        required(row,"participant_code","comparator","case_pack","sequence","workflow","tool_revision")
        if row["sequence"] not in ("AB","BA") or row["workflow"] not in ("baseline","fex"):
            raise ValueError("invalid sequence or workflow")
        if row["exclusion_reason"].strip():
            raise ValueError("exclusions require independently approved protocol amendment")
        flags={k:flag(row,k) for k in METRICS}
        elapsed,timeout=positive(row["elapsed_seconds"]),positive(row["timeout_seconds"])
        if elapsed>timeout:
            raise ValueError("elapsed exceeds declared timeout")
        if flags["completed"] and not all(flags.values()):
            raise ValueError("completion requires every required output to pass")
        key=groups[row["comparator"]][row["participant_code"]]
        if row["workflow"] in key:
            raise ValueError("duplicate participant workflow")
        key[row["workflow"]]=(row,flags,elapsed,timeout)
    reports=[]
    for comparator,people in sorted(groups.items()):
        reductions=[]; base_completed=fex_completed=integrity_failures=0
        sequences=Counter(); timeouts=set(); versions=defaultdict(set)
        allocations=Counter(); packs=set()
        for pair in people.values():
            if set(pair)!={"baseline","fex"}:
                raise ValueError("incomplete paired observations")
            a,af,at,al=pair["baseline"]
            b,bf,bt,bl=pair["fex"]
            if a["sequence"]!=b["sequence"] or a["case_pack"]==b["case_pack"] or al!=bl:
                raise ValueError("inconsistent crossover pair")
            sequences[a["sequence"]]+=1
            packs.update((a["case_pack"],b["case_pack"]))
            allocations[(a["sequence"],a["case_pack"])]+=1
            timeouts.add(al)
            versions["baseline"].add(a["tool_revision"]); versions["fex"].add(b["tool_revision"])
            base_completed+=af["completed"];fex_completed+=bf["completed"]
            integrity_failures+=not (bf["original_digest_match"] and bf["correct_actor_attribution"])
            # Include failed and timed-out tasks using the registered penalty.
            at=at if af["completed"] else al
            bt=bt if bf["completed"] else bl
            reductions.append(100*(at-bt)/at)
        if len(timeouts)!=1 or any(len(v)!=1 for v in versions.values()):
            raise ValueError("mixed versions or timeout within comparator")
        n=len(reductions); med=statistics.median(reductions)
        ci=interval(reductions) if n>=20 else None
        balanced=(len(packs)==2 and max(allocations[(seq,pack)] for seq in ("AB","BA") for pack in packs)-min(allocations[(seq,pack)] for seq in ("AB","BA") for pack in packs)<=1)
        sufficient=n>=20 and balanced
        passed=sufficient and med>=20 and ci[0]>0 and integrity_failures==0 and fex_completed>=base_completed
        reports.append({"comparator":comparator,"pairs":n,"sequence_counts":dict(sequences),"balanced_case_allocation":balanced,
                        "median_paired_time_reduction_percent":med,"bootstrap_95_percent_interval":ci,
                        "baseline_completed":base_completed,"fex_completed":fex_completed,
                        "fex_integrity_failures":integrity_failures,
                        "gate":"PASS_PILOT" if passed else ("FAIL_PILOT" if sufficient else "INSUFFICIENT_DESIGN")})
    return {"status":"ANALYZED_UNVERIFIED_INPUT" if reports else "NO_OBSERVATIONS",
            "comparators":reports,"limitations":"Requires independent provenance and actual matched workflow; not vendor-wide superiority."}

def buyer(rows):
    seen=set();qualified=pilots=intents=0
    for row in rows:
        required(row,"prospect_code","organization_type","role","current_workflow","consent_reference")
        if row["prospect_code"] in seen: raise ValueError("duplicate prospect")
        seen.add(row["prospect_code"])
        vals={k:flag(row,k) for k in ("budget_authority","pain_validated","pilot_agreed","pilot_completed","written_intent")}
        if vals["pilot_completed"] and not vals["pilot_agreed"]: raise ValueError("pilot chronology invalid")
        if vals["written_intent"]:
            required(row,"price_range","currency")
            if not (vals["budget_authority"] and vals["pilot_completed"]): raise ValueError("intent requires completed pilot and budget authority")
        qualified+=vals["budget_authority"] and vals["pain_validated"]
        pilots+=vals["pilot_completed"]
        intents+=vals["written_intent"]
    return {"status":"ANALYZED_UNVERIFIED_INPUT" if rows else "NO_OBSERVATIONS",
            "prospects":len(seen),"qualified":qualified,"completed_pilots":pilots,"written_intents":intents,
            "gate":"TARGET_MET_UNVERIFIED" if qualified>=10 and pilots>=3 and intents>=1 else "TARGET_NOT_MET",
            "limitations":"Input records need independent consent, scope and budget verification; no revenue claim."}

def judge(rows):
    groups=defaultdict(dict)
    for row in rows:
        required(row,"event","submission_revision","reviewer_code","evidence_references")
        group=groups[(row["event"],row["submission_revision"])]
        if row["reviewer_code"] in group: raise ValueError("duplicate reviewer")
        eligible=flag(row,"eligibility_pass")
        scores=[]
        for criterion in CRITERIA:
            value=row[criterion+"_1_to_5"]
            if value not in ("1","2","3","4","5"): raise ValueError("invalid score")
            scores.append(int(value))
        group[row["reviewer_code"]]=(eligible,scores)
    out=[]
    for (event,revision),group in sorted(groups.items()):
        entries=list(group.values())
        eligible=all(e[0] for e in entries)
        averages=[statistics.mean(e[1][i] for e in entries) for i in range(5)]
        totals=[sum(e[1]) for e in entries]
        out.append({"event":event,"submission_revision":revision,"reviewers":len(entries),
                    "all_eligible":eligible,"criterion_means":dict(zip(CRITERIA,averages)),
                    "mock_mean_out_of_25":statistics.mean(totals) if eligible and len(entries)>=3 else None,
                    "mock_score_range":[min(totals),max(totals)] if eligible and len(entries)>=3 else None})
    return {"status":"ANALYZED_UNVERIFIED_INPUT" if out else "NO_OBSERVATIONS",
            "panels":out,"limitations":"Mock scores, not official judging or winning probabilities; reviewer independence must be established separately."}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind",choices=("workflow-study","buyer-study","mock-judge"))
    parser.add_argument("csv",type=Path)
    args=parser.parse_args()
    fn={"workflow-study":workflow,"buyer-study":buyer,"mock-judge":judge}[args.kind]
    print(json.dumps(fn(read_rows(args.csv,args.kind)),indent=2,allow_nan=False))

if __name__=="__main__":
    main()
