# Isolated dependency-security trial — 2026-12-16

Base cd48155eca5da9d521a2754f56a61015e8300153, successful run 49700664922: 80/80 offline tests; seven moderate lock-graph findings; no flagged package bytes in inspected esbuild outputs.

Advisories: https://github.com/advisories/GHSA-4x64-245j-54h4 ; https://github.com/advisories/GHSA-2xp8-p559-r942 ; https://github.com/advisories/GHSA-9j36-46c5-8qff . Patched css-what 8.1.0 is outside current cheerio-select and css-select 5 dependency ranges. The npm force fix proposes breaking Forge downgrade. No change to approved package or lockfile.

Experiment runs only on this isolated branch. It creates a temporary copy and tries exact css-what 8.1.0 and css-select 7.0.0 overrides, resolves lockfile without lifecycle scripts, tests actual Cheerio selectors and manifest validation, runs regression tests, builds four outputs, verifies bundled Rovo handoff semantics and requires a moderate-threshold audit. Failure is a useful blocker, not grounds to weaken checks. A pass is not upstream support or live Forge acceptance. No secrets, payments, deployment or customer data. Candidate lockfile is not promoted. Independently verify exact resolved graph and upstream compatibility before accepting any patch.
