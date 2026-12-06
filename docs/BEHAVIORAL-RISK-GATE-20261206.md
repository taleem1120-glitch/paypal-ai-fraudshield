# Behavioral fraud research gate — 2026-12-06

Decision: PASS_DESCRIPTIVE for the second synthetic benchmark only. HOLD all production promotion, contest replacement and commercial accuracy claims. No paid resource or credential changes.

Implemented research/behavioral_features.py: point-in-time USD cents events, opaque tenant/account/device keys, strict prior observation AND occurrence boundaries, equal decision-time batch isolation, 10-minute/24-hour/30-day counts, log amount to prior mean, log elapsed time, new device, missing device, cold start. No labels used as inputs to feature extraction. Offline batch limit 250000 events and historical per-account limit 4096; not a production streaming implementation or database isolation test. No history truncation on overflow; batch fails. Historical mean and device novelty depend on completeness of observed history, not verified real account tenure.

12/12 unit tests passed on both runs, including prefix invariance, temporal windows, late arrivals, equal-time exclusion, tenant/account partitioning, duplicate rejection, missing device handling and resource bounds. Test isolation concerns the offline feature extractor only.

## Experiment 1
Revision e4fa08ef87a1fb7b6ccec878ac7fb0f376f65b7b. https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47621624878 SUCCESS execution, FAIL holdout gate.
122476 synthetic events; final test 26449 rows/919 positives. Rule: TP112 FP7 FN807 TN25523, precision .94117647, recall .12187160, AP .39299219. Selected behavioral HGB: TP320 FP15 FN599 TN25515, precision .95522388, recall .34820457, AP .78396871. False-positive rate increased; rejected. No reuse of these test rows in next test.

## Experiment 2
Revision 9a2c1a3230d7fe95dba8f3fdc7054932acfba5ab. https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47621737348 SUCCESS execution, PASS_DESCRIPTIVE holdout gate.
Predeclared stricter validation FPR budget 50% of rule FPR, retaining +1 pp recall and precision minima; choose threshold and model exclusively on validation. Original training/validation cohort seed 6042026; fresh separate simulated account cohort seed 70620261 with its own history. 217963 total generated events, including warmup and immature labels; train 66862/1935 fraud, validation 25927/778, test 26209/732. Data digest 36aa7dd797fd44cf3177a95b854d03d21aa59ccee2c00a29b37831add2f5fc78.
Validation AP: rule .41152705, four-input logistic .54463631, four-input HGB .54490635, augmented logistic .78474284, augmented HGB .81672439. Selected augmented HGB threshold .8944877391489622, validation TP243 FP5 vs rule TP104 FP10. Threshold frozen before test.

| Fresh test | Rule | Augmented HGB |
|---|---:|---:|
| TP | 79 | 197 |
| FP | 10 | 8 |
| FN | 653 | 535 |
| TN | 25467 | 25469 |
| Precision | .88764045 | .96097561 |
| Recall | .10792350 | .26912568 |
| FPR | .00039251 | .00031401 |
| AP | .35271207 | .74367942 |

Paired 500-replicate account bootstrap, descriptive 95% intervals for candidate minus rule: recall [0.13057548,0.18977722], precision [0.01719719,0.14116388], FPR [-0.00035612,0.00019588]. FPR interval crosses zero, so lower observed FPR is NOT a statistically established reduction. Synthetic accounts share generator assumptions; test account independence does not establish external validity.

Artifacts: [{"run":47621624878,"artifacts":[{"id":15974964430,"name":"behavioral-fraud-research-metrics","digest":"sha256:598845948de90a10293580a27c81e4caa8591e62f656720c699cdf1db1347b69","expired":false}]},{"run":47621737348,"artifacts":[{"id":15975737851,"name":"behavioral-fraud-research-metrics","digest":"sha256:1e87ddfc9df15cf45a6129c316496c8cff29a73643ec77da8e3f9004ef2c8194","expired":false}]}].

## Limitations and next gate
Simulator assumes fraud bursts and unfamiliar devices, so positive performance is expected under these assumptions; no authentic fraud labels or recent real merchant histories used. No real model deployed or persisted; no production API/schema changes. Need authorized de-identified event histories with observed timestamps and mature labels, documented account/device tokens, legitimate activity and fraud provenance, independent chronological/account holdout, calibration and operational review. Do not claim these synthetic metrics as actual banking detection rates. Commercial gate remains HOLD. Forge support ticket and external audit/second investigator/Auth0 constraints remain unchanged.
