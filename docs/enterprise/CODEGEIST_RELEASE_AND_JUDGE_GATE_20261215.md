# Codegeist release and judge acceptance — operator checklist

Status as of 15 December 2026: offline CI passed at 24351f8b1462b1028ef3e4aaf97abb0fc945007f; all live gates below are OPEN. This checklist supersedes older instructions where they conflict. It is not a record of completed deployment.

## 1. Owner and development installation
- [ ] Use an authorized personal development environment; do not install software on work equipment without permission. Keep the token only in Forge's approved credential mechanism.
- [ ] Confirm Developer Console app ID belongs to a dedicated contest app and record it. Register a new dedicated app if necessary; do not reuse a commercial customer's app.
- [ ] Check actual CLI version, owner identity, development site, Jira, optional Confluence, Rovo eligibility and costs. Stop if paid subscription, card or overage exposure is required.
- [ ] Provision an authorized sustainable HTTPS remote and restricted synthetic PostgreSQL tenant using PILOT.md. Verify exact candidate deployment, migrations, TLS, runtime role, backups and authentication. Do not use actual victim or customer data.
- [ ] Review protected GitHub environment reviewer/branch restrictions; dispatch the explicit development-only path at the verified SHA (see CODEGEIST_BOOTSTRAP_DEPLOY.md). No credentials in logs. Preflight anonymous and wrong-scheme requests must return 401; Bearer with missing binding must fail closed.
- [ ] Install Jira and connect optional Confluence on the same test site. Record the actual shared installation ID as documented by Atlassian app compatibility; verify signed identity contexts rather than guessing. Configure both existing product binding variables to the observed shared ID for this candidate, with exact environment and mapped users. Do not weaken identity checks.
- [ ] Verify live original, altered-original rejection on disposable data, two mapped investigators, unmapped user, permitted issue edits, read-only user, persisted audit and repeat requests. Use approved test tenants for isolation exercise. Record timestamps and actual outcomes.
- [ ] Exercise Rovo with matching, mismatching, missing and malformed references. Verify no original-byte claim. Omit bonus if unavailable.

## 2. Judge delivery — separate release authorization
Official distribution requires a production-environment Forge deployment before enabling public Sharing in Developer Console. This does not authorize touching any existing commercial production app or customer deployment. Only a separate dedicated competition app with isolated synthetic-only infrastructure, after owner approval and verified no-cost terms, may be considered for the contest distribution path. Development install success is not judge readiness.

- [ ] Dedicated app ID and exact approved revision, no paid services or real data. Configure separate contest distribution environment bindings, not development IDs or commercial data.
- [ ] Confirm external judge onboarding before sharing. Existing enterprise remote is restricted to provisioned installation/account bindings. An unrelated site's installation will not automatically be authorized. Arrange an explicit authorized provisioning process for judge-owned test installations and roles, or implement and validate a separately reviewed synthetic-only onboarding architecture. Never allow arbitrary supplied installation/tenant/user identifiers to grant access. No generic public credential or auth bypass. This remains a critical blocker, not a solved feature.
- [ ] Only after approval deploy dedicated contest app to its own distribution environment, enable Sharing (external admin link), choose Jira and optional Confluence as needed, generate link. Check no Marketplace licensing conflict. Keep link scoped to contest distribution and maintain availability through judging.
- [ ] From an independent site admin account, use link and complete all configuration. Verify both products; repeat positive and negative live tests. If judges cannot independently install and exercise the required app, mark NOT READY.
- [ ] Record exact revision, app version, installation and non-secret site context, date, roles, results, CI links, configuration guide and evidence capture references. No token, private keys, real account details or sensitive original bytes in public guide.

## 3. Submission
- [ ] All statements and instructions match live evidence.
- [ ] Confirm final English video public, under five minutes, no unauthorized material.
- [ ] Complete all exact Devpost fields; confirm individual eligibility and rights, project dates, AI tools, feedback, bonus and survey. Enter actual App ID and tested installation link. Check teammate field is appropriate for solo entry.
- [ ] Submit before 22 December 2026 23:00 Baghdad. Preserve confirmation. Freeze submitted code and deployed candidate after deadline; continue elsewhere.
- [ ] Keep authorized test access available during judging (5 January 2027 13:00 PT through 3 February 2027 17:00 PT).

Sources: https://codegeist2026.devpost.com/rules ; https://developer.atlassian.com/platform/forge/distribute-your-apps/ ; https://developer.atlassian.com/platform/forge/app-compatibility/ ; https://developer.atlassian.com/platform/forge/cli-reference/install/ .
