# FraudShield Enterprise X — evidence handoff for independent reviewer

Decision: HOLD commercial GA and contest replacement. The validated development pilot remains running on approved source 14490acd3dffb258abf695e397bd244ec3c441cf; no research code has been deployed. Candidate application code tested at e5827b058c310c6d26ef792a6761e015602e9a96. Later commits add workflows and documentation.

## Verified, reproducible engineering evidence
- Research regression: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47566993258 — 230 Python integration/regression + 12 risk tests, all passed; pip check passed; isolated PostgreSQL.
- Research security scan: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47567121566 — Python locked dependency audit, 19 Forge tests, npm high-severity gate, Trivy HIGH/CRITICAL gate, non-root image configuration. See INTERNAL-SECURITY-REVIEW-20261205.md for image and evidence digests. Scanner coverage and database versions are time-bound.
- Research container runtime acceptance: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47567510241 — SUCCESS: 9/9 expected HTTP responses, no-store and nosniff verified; no case, evidence, receipt or audit side effects; restricted PostgreSQL, non-root UID 65532, read-only filesystem, dropped capabilities, no-new-privileges. Same executed local image passed Trivy HIGH/CRITICAL gate. Workflow revision 772a0ff3ab58db954665782cbcabb2e3750e0b06; image ID sha256:6a96e56d9dba9266f9b9236805cc7aea857b0c696bc937cb441db195cee2abd1. Retained runtime evidence: [{"id":15952746511,"name":"research-runtime-evidence","digest":"sha256:13cdc763656dc05d85d5702b18cd441ff068e846ac7fc77f4d7aad0cda534365","size":20244,"expired":false}]. No authenticated external identity or production deployment established.
- Deployed pilot (different image): live Jira case creation, receipt linkage and reload/reverification, and Confluence editor macro verification of same 403-byte synthetic original. See FEX-1: https://taleem1120.atlassian.net/browse/FEX-1. One distinct live investigator only. Published Confluence page 1638402 (version 1) and persisted receipt confirmed by Confluence API; published-view verification 2026-12-05T21:41:26.916816Z, Railway report-verify HTTP 200 (558 ms), Neon recomputed digest matches original 403 bytes. See OPERATIONAL-ACCEPTANCE-20261205.md.
- Do not add Python and Forge test counts to infer a quality score or percentage of release readiness.

- Later operational regression: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47568706588 — 243 Python tests passed; 120/120 locally signed evidence reads, p95 15.123 ms; disposable restore and verification 0.134604 s. Synthetic isolated CI, not production SLA.
- Public ULB research benchmark initiated at https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47620078397. Historical anonymized card features differ from deployed rule inputs; no promotion or accuracy claim pending results and compatibility review.
- Forge API token renewal blocked by mobile UI; Atlassian support ECOSYS-169452 acknowledged 2026-12-06. Existing token expires 2026-12-07 09:03 UTC; no credential changes. Jira downgrade and second user invitation not confirmed; avoid new billing commitments.

## Independent review scope and acceptance evidence
An external reviewer must work on a disposable environment and synthetic data with written authorization; do not target the live service without separate explicit authorization. No secrets, personal records or production database dumps should be shared.

| Area | Reviewer evidence required |
| --- | --- |
| Identity and access | Genuine organization-scoped Auth0 user token accepted; wrong audience/org, expired token, signed unmapped identity and revoked membership denied; actual second Atlassian investigator has separate audit identity. |
| Tenant isolation | Cross-tenant identifiers cannot disclose or mutate records; restricted SQL role, RLS and append-only grants checked; state the threat model and one-organization-per-deployment limitation. |
| Evidence custody | Compare original bytes/digests, concurrent retry/conflict handling, audit attribution, backup/restore and corruption detection; no claim that a digest establishes provenance. |
| HTTP and container | Check server and reverse-proxy parsing separately from ASGI defenses; resource budgets, non-root operation, secrets, dependency provenance and container scan of the actual promoted digest. |
| Operational readiness | Authenticated latency and error distribution under a declared workload; restore exercise with measured RPO/RTO; quota, retention, logging, alerting and incident-response review. |
| Fraud efficacy | Authorized representative chronological holdout with verified provenance, contemporaneous inputs and matured labels; pre-registered thresholds, coverage, precision/recall/FPR/AP and uncertainty; no extrapolation from synthetic tests. |
| Product usability | Published Confluence report persistence already supported by API and live verification; complete two investigator workflows, accessibility and responsive layout; validate reviewer onboarding independently. |

Review report must record reviewer independence, scope, exact code/image revision, environment, reproduction evidence, severity, remediation, retest results and residual risks. A scanner pass is not independent assurance. Unresolved critical/high security findings block promotion; lower findings require documented disposition. No overall score is assigned in the absence of real-world fraud evidence, external review and live acceptance. Do not contact third parties or share access as part of this document.

## Practical promotion boundary
Freeze the research candidate for review after all applicable automated gates pass. No merge/deploy into the working pilot or replacement of contest submission merely because this document exists. Trial hosting is not sustained production funding. A real second identity, genuine Auth0 session, compatible authorized data, and an independent reviewer are still required. Published Confluence single-identity acceptance is complete.
