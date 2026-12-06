# ULB historical fraud research benchmark — 2026-12-06

Decision: research only, HOLD deployment or replacement of contest submission. No new paid resources requested.

Source: ULB / Worldline September 2013 European card transactions; https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud; https://www.openml.org/search?id=42397&type=data. Full original count check: 284807 rows, 492 fraud labels. Numeric matrix SHA256 3a47ea2934c8839919eb10a68b5775fb53c3914b72ce25e694c952c5b3332e5d.

Initial run https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47620078397 failed due to missing Time on 1597, boolean label format on 42397, and HTTP 404 on 43627. Explicit True/False conversion corrected; strict source count checks unchanged. Successful revision b1053532b44ed9b03891cdf7481bd05796b8a25a: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47620209070.
Retained aggregate report artifact: [{"id":15975222526,"name":"ulb-chronological-research-metrics","digest":"sha256:8a26a9a2d342d3aa932ec7c4dbaf9c05c2f2a73e9973ad139acf165db0b3ee9e","size":2165,"expired":false}].

## Chronological holdout
Train 164540 (358 fraud), validation 48048 (45 fraud), test 55530 (75 fraud). Fixed one-hour embargoes; exact feature duplicates excluded across partitions. No balancing of test data. Thresholds selected only on validation negatives.

| Model | AP | ROC-AUC | Brier |
|---|---:|---:|---:|
| Amount only | .00146191 | .37699865 | .00135316 |
| Logistic | .69175684 | .97337156 | .00068084 |
| HistGradientBoosting | .06787788 | .70475328 | .00367369 |

| Logistic validation FPR target | Test precision | Recall | Test FPR | TP/FP/FN/TN |
|---|---:|---:|---:|---|
| 0.1% | 46.8254% | 78.6667% | 0.120819% | 59/67/16/55388 |
| 0.5% | 19.8777% | 86.6667% | 0.472455% | 65/262/10/55193 |

For 0.1% target, descriptive Wilson 95% recall interval 68.12–86.42%; precision 38.34–55.50%; FPR .09516–.15339%. The observed FPR exceeds the validation target: do not declare target achieved. HGB was severely saturated: at the stringent threshold it detected no cases. No post-hoc tuning or test-driven model promotion. A stronger candidate must be selected on development data then tested on a fresh independent holdout.

Limitations: historical two-day sample; anonymized PCA features not equivalent to the deployed manual-usd-v1 inputs; upstream transformation chronology unknown; label-arrival times unknown; unknown card/customer clusters. The one-hour embargo does not prove label maturity. Results do not establish current production fraud accuracy, independent assessment, or commercial readiness. No raw records or weights committed.

## Remaining independent review
Previous OSTIF correspondence concerning ProofGap X declined capacity outside widely adopted open source infrastructure. No new audit agreement or funding. Automated external tools are not substitutes for human independent review. No new invitations or credential changes.
