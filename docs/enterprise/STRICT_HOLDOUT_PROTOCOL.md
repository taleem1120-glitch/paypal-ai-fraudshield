# Strict holdout evaluation protocol (research candidate)

Run locally on authorized minimized data only; never commit the dataset or group manifest. Freeze the policy, cutoff, maturity horizon, pseudonymization and analysis plan before examining holdout results.

Inputs: newline-delimited JSON objects with exactly id, group_id, observed_at, features_available_at, label_finalized_at, label (boolean), transaction (existing TransactionInput schema). IDs are opaque UUIDs; group_id must consistently represent related entities across development and holdout sets. The second file is a nonempty JSON array of all development group UUIDs. All times must carry a timezone. The data owner must independently establish that timestamps reflect actual availability and that the development-group list is complete, and attest to authorization and label quality.

    python -m enterprise_core.strict_holdout HOLDOUT.jsonl DEVELOPMENT_GROUPS.json --cutoff 2026-01-01T00:00:00Z --as-of 2026-04-01T00:00:00Z --maturity-days 30 --provenance authorized_holdout

Dates and 30 days above are illustrative, not universal fraud label maturity. Determine a suitable horizon with the data owner. The gate rejects overlapping declared groups, duplicate IDs and JSON keys, future features, labels outside the observation window, immature observations and invalid input. It retains abstentions and the existing matched-coverage baseline. Reports contain aggregate metrics, digests, chronology settings and group counts; no row identifiers. Small groups and aggregate output may still pose disclosure risks; obtain owner approval before sharing.

A successful gate establishes internal consistency only. It does not verify independently supplied labels, actual feature availability, completeness of development groups, representative sampling, privacy compliance, or real-world efficacy. No production scoring changes, no claim of external validation, and no change to the competition submission.
