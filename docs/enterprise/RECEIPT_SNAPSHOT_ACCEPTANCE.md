# Immutable receipt review snapshots — 2026-12-15

Parent e1f5aed77e8b16e46e201904d580d28f68de9a15. Prior offline Forge workflow 49555151829 passed (receipt tests, locked dependency installation and audit, synthetic manifest validation and both view bundles).

New defensive hardening: capture the reviewed expected receipt before the first await, and freeze the flat candidate and observed receipt supplied to verification callbacks. Four targeted mutation scenarios failed on the parent, while ordinary linkage succeeded (1/5). After the change, all five new and four preceding targeted input tests passed locally (9/9) using Node 22.16.0 and synthetic mocked requests. Source parent blob matched 443e246ec823680fc89338e27d90c64248d54581.

These scenarios test mutable in-process references and trusted callback contracts, not exploitation of a live Jira site. Jira properties still lack atomic compare-and-set in this workflow. The tests do not prove cross-client atomicity, live Forge access, or a security certification. Full offline CI rerun pending. No deployment, live credentials, or paid services.

Reproduce: node --test forge/test/receipt-snapshot.test.mjs forge/test/receipt-input-integrity.test.mjs
