# Hosted demo — final operator and submission draft

Candidate parent 15dccd6467167b75dd37f56290504dc53c825cb2: all 52 tests and offline bundle verification passed in run 49603723838. The esbuild output attributed zero bytes to css-what, css-select, cheerio, cheerio-select and @forge/manifest; seven moderate npm findings remain in the lock graph. This is not live Forge or independent security acceptance.

## Desktop handoff (not executed)
1. Use an authorized computer and an isolated checkout of engineering/codegeist-hosted-demo. Confirm Node and the approved Forge CLI version. Authenticate to GitHub CLI and Forge using supported secure mechanisms; do not share tokens. No work-device installation without permission.
2. With a clean checkout, run `node forge/scripts/check-hosted-ci.mjs APPROVED_40_CHARACTER_SHA` using the actual final approved commit SHA. The new read-only gate checks the exact commit and latest successful push CI on the dedicated branch. This check neither deploys nor authorizes spending.
3. In Developer Console verify a dedicated competition app ID; if necessary register a separate app using `forge register` from a disposable copy. Registration updates the manifest, so retain a redacted record of that deployment-only change, do not accidentally register over an existing app, and do not commit credentials. No commercial app may be used. Configure the manifest variable FRAUDSHIELD_FORGE_APP_ID to the actual dedicated app ARI when the manifest uses variable syntax.
4. Verify Developer Space billing, payment-method requirements, monthly usage allowance, overage handling and judging-period access. If zero-cost operation cannot be established, stop. Review official rules. From forge/ run npm ci --ignore-scripts --no-audit --no-fund, npm test and forge lint. Only with approval deploy development, install Jira and connect optional Confluence, then perform the live exercise in CODEGEIST_HOSTED_JUDGE_EXERCISE.md. Rovo bonus requires actual execution.
5. For external installer sharing, only the separate competition app may be deployed to its own production distribution environment after owner approval, cost verification and successful live checks. Enable Sharing in Developer Console, generate the installation link and rehearse on an independent test site. Never represent developer-only install as external installability.
6. Keep the tested version available through judging, subject to confirmed cost and usage conditions. No placeholder IDs, video links or installer URLs.

## Copy-ready Devpost draft (conditional on live verification)
**Name:** FraudShield Enterprise X — Synthetic Evidence Handoff Demo
**Tagline:** Reproducible evidence reference checks across Jira and Confluence.
**Inspiration:** Investigation teams need a repeatable way to check whether colleagues refer to the same retained bytes. This demonstration brings a cryptographic reference check into the work-item and report handoff.
**What it does:** The Forge-hosted demo uses a built-in public fictional checkout. A Jira user can verify and link its SHA-256 receipt using Jira issue permissions. A Confluence macro can verify the same reference and reject an altered digest. A Rovo action compares supplied references and distinguishes reference equality from membership in the built-in fixture. No external database or custom remote is required.
**Technical implementation:** Forge UI Kit issue panel and macro, hosted resolver, SHA-256 of a fixed 103-byte public fixture, dedicated Jira issue property, strict receipt validation and read-only Rovo action. No actual enterprise evidence ingestion, custody audit, customer identity mapping, live fraud detection or source authenticity determination in this demo. Existing enterprise backend is separate.
**Category:** Apps for Business Teams; reproducible cross-team investigation handoffs.
**What changed:** The original fraud-triage project predates the competition. During the contest we added the Forge integration, receipt validation, a separately hosted public fixture path, reference comparison and engineering tests. Confirm actual dates and eligibility.
**AI tools:** ChatGPT and Codex assisted development; Rovo is an optional demonstrated feature. Complete the actual disclosure questions truthfully.
**Bonus:** claim Rovo-related eligibility only if the installed agent is exercised and the current rules support it.

## English video captions (3:45 target; record only live installed behavior)
0:00–0:25: "FraudShield demonstrates a repeatable evidence handoff with public synthetic data."
0:25–1:15: Open the Jira issue, show the exact sample, verify and link, then reload and verify.
1:15–2:05: Copy the receipt into the Confluence macro. Verify the public fixture.
2:05–2:45: Alter one digest character, show rejection, restore the correct value.
2:45–3:20: If Rovo works live, compare matching and non-fixture references. Show reference-only results.
3:20–3:45: Explain Jira permissions, absence of an external remote and limited synthetic scope. Close with the tested installer path. Do not claim enterprise custody or fraud detection.
Upload the public video under five minutes; check signed-out viewability. Confirm exact App ID, installer, project date, eligibility and all Devpost questions. Deadline 22 December 2026 23:00 Baghdad. No submission or deployment performed.

Official sources: https://developer.atlassian.com/platform/forge/distribute-your-apps/ ; https://developer.atlassian.com/platform/forge/cli-reference/register/ ; https://developer.atlassian.com/platform/forge/forge-platform-pricing/ ; https://developer.atlassian.com/platform/forge/developer-space/billing-for-developer-spaces/ ; https://codegeist2026.devpost.com/rules .
