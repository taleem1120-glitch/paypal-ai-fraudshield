# Unified candidate — 2026-12-09

HOLD production and commercial GA. This is an unverified integration candidate, not a release. Source enterprise revision: 261aea7efc2cbc12bcf7e8a2857f3c3322063ed8. Commercial source revision: 9f4c460f1707b35929f8803c144eb0a67e870c24. Prior results are historical and not evidence for the new revision.

Integrated commercial source changes where the enterprise source was unchanged: database digest constraint and runtime validation, atomic receipt retries, request framing, one-to-one Forge bindings, strict scoring inputs, risk evaluation and evidence verifier, with associated tests. Both sets of PostgreSQL tests are retained; CI carries the commercial packaged HTTP checks and image revision artifacts forward for enterprise-targeted PRs. No live deployment workflows or historic acceptance assertions copied. No production migration, secret, external account or frozen competition revision changed.

Require exact candidate CI, inspect packaged security artifacts, verify real separate Forge actors and Auth0, validate representative labeled fraud outcomes and obtain independent review before commercial release. Migration 006 needs separate authorized rollout and backup/recovery rehearsal. No automatic promotion.
