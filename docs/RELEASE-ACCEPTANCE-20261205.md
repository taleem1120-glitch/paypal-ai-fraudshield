# FraudShield Enterprise X — release acceptance decision (2026-12-05)

Status: DEVELOPMENT PILOT, not commercial GA, not a contest replacement.

## Verified evidence
- Approved candidate: 14490acd3dffb258abf695e397bd244ec3c441cf.
- Full CI: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47546278310 ; isolated integrity CI: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47546278079 .
- Container scan and publish: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47553310177 ; immutable image digest sha256:21b756916db5e8ed91769d2bf1ddc8d3c8fa99ddab2d62fc86257e1797b51b28 .
- Anonymous pull: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47553511717 .
- External HTTPS and fail-closed checks: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47557464537 .
- Forge development deploy 2.0.0: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47558239506 .
- Existing Jira/Confluence installations and public Auth0 OIDC discovery: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47559605839 .
- Bounded 32-request read-only smoke test: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47559767170 . Not authenticated throughput, load capacity or availability SLA.

## Source review and competitive positioning
The approved API explicitly provisions one organization per deployment. Do not claim self-service multi-organization SaaS onboarding. The manual-usd-v1 rule engine abstains when indicators are missing or currency is unsupported; the four hand-weighted indicators are not a trained or calibrated fraud model. No verified fraud discrimination metric is available. Synthetic sample smoke tests cannot establish clinical or commercial fraud accuracy. Evidence integrity and workflow integration are the more defensible initial selling proposition.

Public feature comparison, not head-to-head testing:
- Stripe Radar combines ML risk scoring with custom rules and review: https://stripe.com/guides/primer-on-machine-learning-for-fraud-protection .
- Sift combines network and business signals for risk decisioning: https://sift.com/why-sift/ .
- Magnet One provides case management and evidence chain-of-custody workflows: https://www.magnetforensics.com/products/magnet-one/ .
- FEX differentiator hypothesis: explainable payment-risk triage with original-evidence verification through Jira and Confluence. No claim of superiority or feature exclusivity.

## Blocking acceptance gates
1. Railway administrator applies six explicit Forge pilot runtime variables, preserves existing isolated database URL, and redeploys. No production DB or paid upgrade. Confirm exact app, installation, environment and signed user/module context; do not broaden checks to get a passing demo. Official reference https://developer.atlassian.com/platform/forge/remote/essentials/ (environment ARI abbreviated in table and composite in full example; real signed invocation is decisive).
2. FEX-1 live acceptance: first authorized investigator opens synthetic case, verifies original, links receipt, reloads; second distinct authorized investigator verifies same original; unmapped user denied; Confluence macro verifies same original. No fake principals or direct DB inserts represented as UI acceptance. Verify unchanged original hash and appropriate audit records.
3. Auth0 positive authorization: authentic organization-scoped token of approved test user; authenticated case read; wrong organization, audience, expired token, unmapped account denied. Discovery is not authentication.
4. Evaluation of risk: obtain authorized, de-identified labeled transactions with contemporaneous USD amount and all three indicators, both fraud and legitimate examples, timestamp and label availability. Use chronological holdout; compare amount-only and existing rules; publish precision, recall, FPR, PR-AUC and abstention coverage, class counts, confidence intervals, and threshold trade-offs. Do not impute missing signals from labels or use private victim evidence. See https://doi.org/10.1145/3858063.3858860 .
5. Independent reviewer and authenticated throughput/backup recovery acceptance. Record reviewer identity, scope, findings, remediation, retests; internal CI is not independent.
6. Judge-safe onboarding: verify contest deadlines and eligibility, installation instructions and separation from private pilot. No replacement of frozen submission without verified rule compliance and improved validated candidate.
7. Commercial: review retention, incident response, ongoing hosting budget/limits, customer support, privacy and legal obligations. Trial hosting not evidence of sustainable free production.

Release decision: HOLD commercial GA and contest replacement. Preserve successful candidate and deployment branch. No production modifications or paid subscriptions. Only synthetic data in hosted pilot. Tracking: https://taleem1120.atlassian.net/browse/FEX-1 .
