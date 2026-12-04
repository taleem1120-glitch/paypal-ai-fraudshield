# Offline card-signal experiment

Reproduce with the enterprise dependency lock and the public [synthetic dataset at the evaluated revision](https://huggingface.co/datasets/abidlabs/synthetic-fraud-100/blob/dada1f8594c047a9b493e35a0c82a0ec59fa74a1/synthetic-fraud-100.csv). Download the original CSV and run:

    python -m scripts.benchmark_external_card_signals synthetic-fraud-100.csv

The runner verifies the file digest. The author's split contains 80 training records and 20 test records, with 10 fraud labels in the test set. Scaling and logistic regression are fitted on training records only. Features are amount, distance from home, foreign transaction, new device and 24-hour count. The last count is used as supplied; a live integration would have to establish that it was available at decision time. Scores at least 0.90 generate an alert and those from 0.50 up to 0.90 enter manual review. These fixed research cutoffs are not calibrated production probabilities.

| Route on the same 20 records | Current enterprise intake | Research candidate |
|---|---:|---:|
| Fraud alerted | 0 | 8 |
| Legitimate alerted | 0 | 0 |
| Fraud sent only to manual review | 10 | 2 |
| Legitimate sent only to manual review | 10 | 2 |
| Fraud outside both queues | 0 | 0 |
| Total records queued | 20 | 12 |

The current intake receives the supported amount and USD currency; the dataset has no account-age field or matching caller-supplied enterprise indicators. It abstained on all rows. The candidate uses a different feature interface and additional information. This compares two integration paths, not algorithms with equal inputs. The author's hand-generated, balanced, nonchronological sample is small and known. No analyst reviewed the referrals. The result does not measure field effectiveness, production false-positive rates, or investigator time. No production scoring or payment behavior changed.
