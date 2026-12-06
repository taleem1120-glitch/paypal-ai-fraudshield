# Authorized behavioral-data evaluation — 2026-12-06

Scope: offline research only. No production deployment or model serialization. Existing synthetic model and frozen contest submission unchanged.

## Implementation and verified tests
- research/behavioral_data_intake.py: exact CSV schema; opaque lowercase 256-bit hex identifiers (format only, not proof of anonymization), bounded file/event counts; USD integer cents; occurrence/observation ordering; duplicate rejection; explicit binary flags and unknowns; labels and availability time paired; source row contents omitted from validation errors.
- research/behavioral_external_evaluation.py: decision-time chronological partitions; labels available by each partition boundary; unknown or delayed labels excluded from metrics but retained for historical features; missing flags abstain; recall denominator includes all mature fraud, including abstentions; report coverage and account overlap. Threshold chosen on validation only; precision >=95% and >=baseline+1pp, recall >=baseline+1pp, validation FPR <=50% baseline, holdout FPR <=baseline. These are descriptive gates, not evidence of statistical superiority. The precision floor applies to the point estimate, not confidence lower bound.
- Tests at exact revision 5fd540fa668f5bd7b5cfa54378b3fdd3386c630f: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47622218667 SUCCESS. 24 history/intake tests and 6 evaluator tests (30/30, including 12 existing history tests), pip check passed. Evaluator fixture deliberately has a perfect baseline and correctly rejects promotion. No external fraud records evaluated.

## Authorized dataset contract
Header:
```csv
tenant_token,account_token,transaction_token,occurred_at_epoch,observed_at_epoch,amount_usd_cents,device_token,country_mismatch,new_account,unusual_activity,fraud_label,label_available_at_epoch
```
Data owner should use stable, domain-separated keyed pseudonyms, with secret retained only by owner; do not supply names, emails, card numbers, credentials, raw device identifiers, or key material. Tokens are linkage identifiers, not proof of de-identification. Epoch seconds UTC, canonical integer cents; flags 0/1 or blank for unknown, label 0/1 or blank; missing device blank. Label availability is first observed confirmed classification, not reconstructed from future data. Verify completeness, source permission, definition of each flag, label maturation, representativeness and review bias before evaluation. Sort by observed time. No raw private records in GitHub, Jira or CI. Max 100 MiB, 250000 events, existing per-account historical cap 4096. This is a bounded batch implementation, not a live multi-tenant service. Overflows fail rather than silently truncate. Train/test account overlap is reported, not prohibited. No inference from this to independent-account validation.

Run locally in an approved isolated environment (example epoch cutoffs only, not a preregistered split):
```sh
PYTHONPATH=. python research/behavioral_external_evaluation.py --csv /private/authorized.csv --cutoffs 1780272000 1785542400 1790812800 --out /private/aggregate-report.json
```

## Prior-probability sensitivity (analytical, not new test)
Use observed synthetic test conditional recall 197/732 and FPR 8/25477 from run 47621737348. Holding these fixed hypothetically, precision = recall*p/(recall*p+FPR*(1-p)). Maximum FPR compatible with 95% precision = recall*p/(19*(1-p)). This assumption may fail under actual distribution shift.
- Prevalence 0.1000%: hypothetical precision 46.18%; maximum FPR for 95% precision 0.00142%.
- Prevalence 0.1351%: hypothetical precision 53.69%; maximum FPR for 95% precision 0.00192%.
- Prevalence 0.5000%: hypothetical precision 81.16%; maximum FPR for 95% precision 0.00712%.
- Prevalence 1.0000%: hypothetical precision 89.65%; maximum FPR for 95% precision 0.01431%.
- Prevalence 2.7928%: hypothetical precision 96.10%; maximum FPR for 95% precision 0.04070%.
This demonstrates why the synthetic 96.10% precision cannot be extrapolated to low-prevalence banking environments. Do not infer new model performance or real-world recall improvement. Additional independent real data and operational/identity/external audit gates remain open. No paid services or credentials changed.
