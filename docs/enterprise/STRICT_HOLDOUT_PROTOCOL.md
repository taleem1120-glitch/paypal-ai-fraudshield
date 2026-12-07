# Strict holdout evaluation protocol (research candidate)

Run locally on authorized minimized data only; never commit the dataset or group manifest. Freeze the policy, cutoff, maturity horizon, pseudonymization and analysis plan before examining holdout results.

Inputs: newline-delimited JSON objects with exactly id, group_id, observed_at, features_available_at, label_finalized_at, label (boolean), transaction (existing TransactionInput schema). IDs are opaque UUIDs; group_id must consistently represent related entities across development and holdout sets. The second file is a nonempty JSON array of all development group UUIDs. All times must carry a timezone. The data owner must independently establish that timestamps reflect actual availability and that the development-group list is complete, and attest to authorization and label quality.

    python -m enterprise_core.strict_holdout HOLDOUT.jsonl DEVELOPMENT_GROUPS.json --cutoff 2026-01-01T00:00:00Z --as-of 2026-04-01T00:00:00Z --maturity-days 30 --provenance authorized_holdout

Dates and 30 days above are illustrative, not universal fraud label maturity. Determine a suitable horizon with the data owner. The gate rejects overlapping declared groups, duplicate IDs and JSON keys, future features, labels outside the observation window, immature observations and invalid input. It retains abstentions and the existing matched-coverage baseline. Reports contain aggregate metrics, digests, chronology settings and group counts; no row identifiers. Small groups and aggregate output may still pose disclosure risks; obtain owner approval before sharing.

A successful gate establishes internal consistency only. It does not verify independently supplied labels, actual feature availability, completeness of development groups, representative sampling, privacy compliance, or real-world efficacy. No production scoring changes, no claim of external validation, and no change to the competition submission.

## Paired group-aware uncertainty (v2)

The report includes exploratory 95% percentile bootstrap intervals for policy-minus-baseline differences in all-fraud alert recall and all-legitimate false-alert rate. Resample entire declared related groups using identical draws for both arms (1,000 replicates, seed 20261207). Abstentions stay in class denominators. Intervals are suppressed below 20 groups, below 10 groups containing the relevant class, when more than 5% of replicates lack the relevant class, or when the 2-million-draw work budget would be exceeded. These pragmatic thresholds do not establish adequate power or nominal coverage. The method assumes independence between groups; the assumption and completeness of groups remain unverified. Existing row-level Wilson intervals assume independent observations and are not authoritative under clustering. No production policy or efficacy claim changes.
