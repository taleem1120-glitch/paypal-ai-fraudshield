# Enterprise risk evaluation protocol

Status: isolated research candidate; not deployed. Base: 14490acd3dffb258abf695e397bd244ec3c441cf.

The existing manual-usd-v1 rule weights remain unchanged. Core scoring now rejects ambiguous non-boolean indicators. The new evaluator measures the exact enterprise rule, not the older Streamlit anomaly detector. Existing evaluation.py also supports labeled prediction metrics; the new functionality adds temporal label availability, threshold calibration, tied-score AP, and an amount-only common-support comparator.

## Required data
CSV header exactly:
transaction_id,occurred_at,features_as_of,label_available_at,amount,currency,country_mismatch,new_account,unusual_activity,fraud_label

Use pseudonymous unique transaction IDs, offset-aware ISO timestamps, decimal amounts, ISO uppercase currencies, 0/1 or blank indicators, and independently established 0/1 labels. No PANs, names, addresses, victim records or access credentials. Owner must establish lawful permission, indicator definitions, provenance, missingness and representative sampling. Do not infer missing flags from fraud labels. All features must have existed at the transaction time. Negative labels need a documented maturation policy. Timestamp validation is not independent proof of provenance.

Run locally on authorized data only:
```sh
python risk_evaluation.py /private/path/transactions.csv --cutoff 2026-06-01T00:00:00Z --as-of 2026-12-01T00:00:00Z
```
Dates are examples, not an approved split. Pre-register cutoffs, minimum recall and sample targets before viewing holdout results. Default 30 examples per class on common support is an engineering sanity minimum, NOT adequate statistical power for commercial validation. Calibration selects positive score thresholds minimizing scored FPR subject to recall across all fraud including abstentions. Zero is not an actionable positive score. A threshold may be infeasible; no automatic promotion. Report fixed threshold 60 and fixed amount-only comparator >1000 USD on common support and all USD separately. Report class coverage, confusion counts, AP and Wilson intervals. AP is stepwise area; not trapezoidal PR-AUC. Wilson intervals assume independent observations; use clustered uncertainty and multiple time windows before commercial adoption.

## Evidence and limitations
- Full Python regression with isolated PostgreSQL: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47566069686 (224 existing + 12 new tests passed; pip check passed; tested commit c146c887a3331179aa8e06acb4ad083c19a47c90).
- Targeted tests: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47565822437 (12/12).
- Synthetic tests establish metric correctness and input hardening, not true fraud accuracy or lower FPR.
- Research references: https://doi.org/10.1145/3858063.3858860 and https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_5_ModelValidationAndSelection/ValidationStrategies.html .
- ULB anonymized PCA data and IEEE-CIS hidden feature meanings cannot be presumed to match the current three indicators. Simulated payment datasets are not real-world validation. No compatible authorized real dataset verified here.
- No learned weights, auto-blocking, production deployment, judge submission replacement or new score claim.
- Remaining: representative held-out evaluation, independent review, distinct signed identity tests and positive Auth0 acceptance. FEX-1 tracks live acceptance.
