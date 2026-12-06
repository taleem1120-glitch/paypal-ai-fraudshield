# Same-input fraud research gate — 2026-12-06

Decision: HOLD. No promotion, deployment, contest replacement, new paid subscription or production credential change.

Input contract verified against risk_intelligence.py and risk_evaluation.py: USD amount and three explicit booleans (country mismatch, new account, unusual activity). Non-USD and unknown indicators abstain; feature timestamps precede/equal occurrence; label availability must follow occurrence; distinct transaction IDs; chronological label-mature partitions. Research model uses log amount and flags, not a serialized production model.

Experiment 1 https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47620751917 SUCCESS (execution); NO_CANDIDATE (acceptance). Simulated 2026 observations only. Validation AP .55955257 fixed rules, .69516563 logistic, .70679077 monotone HGB. Neither candidate met joint recall +1 pp, precision +1 pp, and no FPR increase.

Experiment 2 revision faeb7061aa822e0566d2719288bea3d483fce8c6: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47620922114 SUCCESS (execution); NO_CANDIDATE (acceptance). Original development partitions preserved; fresh simulated holdout seed 1770493, no use of prior test observations for model fitting. Exact tied-score threshold sweep on validation only. Four prespecified candidate families in this second experiment.
Data digest: 7f23181d6614c73a6f29c731a3bd1688bef2cb8e7bae3abfc51188033a16de0a. Matured train 47986 (865 fraud), validation 23988 (414), fresh test 35992 (792); scored test 35036. No candidate passed validation, so no candidate test predictions/metrics are claimed.

| Validation ranking | AP | Best recall at fixed baseline FPR | Precision at that point |
|---|---:|---:|---:|
| Fixed rules | .55955257 | .32850242 | .93793103 |
| Logistic | .69516563 | .32367150 | .93706294 |
| Quadratic interactions | .71023530 | .33091787 | .93835616 |
| Monotone HGB | .70679077 | .34299517 | .94039735 |
| Flexible amount HGB | .71230056 | .32125604 | .93661972 |

Monotone HGB found 142 vs 136 true fraud detections with 9 false alarms each, recall +1.449 pp, precision +0.2466 pp. Misses precision improvement requirement +1 pp. Validation selection only, not independent confirmation. Fixed-rule fresh test precision .90555556, all-fraud recall .20580808, FPR .00049610, coverage .97343854. Do not compare these synthetic figures against ULB model scores on different features and datasets. No post-hoc relaxation of acceptance thresholds.

## Recent public source screening
- https://data.mendeley.com/datasets/s83xr4fsv9/1 ; https://pmc.ncbi.nlm.nih.gov/articles/PMC13519252/ : January 2026 public demonstration logs, PCA inputs not exact manual flags, default legitimate labels for non-reviewed ALLOW transactions; verification bias. Not representative payment institution ground truth.
- https://data.mendeley.com/datasets/ktbthg777x/2 : November 2025 publication, one million synthetic USD transactions, not genuine fraud data. Exact flags and historical label timing not verified.
- https://data.mendeley.com/datasets/wsc4tkgk26/1 : November 2026 publication, 100057 synthetic observations with 2024 simulated dates. No verified compatible four-feature/observed-label-time mapping.
- https://huggingface.co/datasets/abidlabs/synthetic-fraud-demo : ten synthetic rows, explicitly not intended for model evaluation. No efficacy claim.
- https://github.com/codevalhalla/ml-ecommerce-fraud-detection : synthetic 2024-era e-commerce fields; currency and feature/label timing provenance not established for our contract.
No source downloaded or represented as independently evaluated here. No public real recent source satisfying exact inputs, representative prevalence and observed label availability established by this search.

External acceptance requires authorized de-identified USD transactions; documented contemporaneous definitions of each of the three flags; stable unique IDs; occurrence, features-as-of, and observed label availability timestamps; fraud and legitimate labels verified without alert-only verification bias; distinct chronological training/validation/final holdout and enough positive examples. Use the existing --csv and --cutoffs arguments offline; do not commit raw records. Data owner provenance review remains necessary. No model weights retained; synthetic simulator only, no commercial accuracy claim.
