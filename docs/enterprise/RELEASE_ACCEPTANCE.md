# FraudShield Enterprise X — release acceptance

## Release gates

Do not mark a release production-ready until all gates have evidence tied to the same immutable commit.

| Gate | Required evidence |
| --- | --- |
| CI | Successful regression, PostgreSQL RLS, restore, Forge contracts, manifest, bundle and hosted container smoke checks |
| Security | Independent review, dependency and container scans, remediated or explicitly accepted findings |
| Identity | Real Auth0 organization login, expired token, wrong audience, revoked membership |
| Forge | Authorized sandbox deployment, Jira and Confluence installation, mapped and unmapped actors, revoke access, upgrade and uninstall |
| Fraud evaluation | Authorized independently labeled temporal holdout, baseline comparison, sample counts, precision, recall, F1, false positives, abstention and coverage by currency |
| Operations | HTTPS, bounded requests, rate limits, encrypted backup, tested recovery and incident procedure |
| Commercial | Buyer acceptance, agreed scope, retention, support, licensing and pricing |
| Competition | Official rules, eligibility, submission receipt and live demonstration verified |

Record commit SHA, date, environment, tester, result, evidence link and unresolved findings for each gate. Missing evidence is NOT RUN, never PASS.

## Benchmark protocol

Freeze policy and model before the holdout is inspected. Split by time and keep related transactions together to reduce leakage. Obtain labels independently from authorized adjudicated outcomes. Exclude customer identifiers from metric exports. Compare against a simple rule baseline on identical rows. Use evaluation.evaluate_labeled_predictions for the final metrics; report coverage and recall including abstained fraud, not just conditional performance. Report sample sizes and uncertainty; small groups are inconclusive. Synthetic examples validate logic only.

## Commercial differentiation hypothesis

The product is an investigation workbench, not a replacement for payment authorization or a validated real-time fraud prevention platform. Its proposed differentiation is reproducible assessment receipts, retained original bytes, custody events and human-directed Jira/Confluence handoff. Validate against incumbent workflows in a timed buyer exercise; do not claim superiority without comparable measurements.

Pilot offer: scoped installation, integration, training and support. Start with fictional evidence and authorized test accounts; never import live payment data before contractual and security approval. No price, SLA, certification or fraud-loss savings is promised here.

## Demonstration

1. Open a synthetic case and submit a fictional transaction.
2. Explain the score and reasons, including abstention for incomplete indicators.
3. Preserve the assessment and export the original bytes.
4. Link the receipt in Jira and verify it in Confluence.
5. Revoke a mapped actor and confirm access denial.
6. Show custody events and the successful restore exercise.

Record the actual installed workflow before advertising a live integration. No customer data, secrets or bearer tokens in recordings.
