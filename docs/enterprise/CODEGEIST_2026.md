# Codegeist 2026 submission gate

Deadline **December 22, 2026 at 12:00 PM PST** (20:00 UTC, 23:00 Baghdad).
Proposed category: **Apps for Business Teams**. The entry demonstrates evidence handoff from Jira to Confluence for financial investigations. An existing app needs a qualifying Forge update or rebuild during the contest period. Confirm entrant and submission eligibility against the current rules.

- [Official rules](https://codegeist2026.devpost.com/rules)
- [Codegeist resources](https://codegeist2026.devpost.com/resources)
- [Forge demo site provisioning](https://developer.atlassian.com/platform/forge/provision-a-demo-development-site/)

## Isolated deployment

1. Use Node.js 24.22.3 and Forge CLI 16.1.0. Authenticate as the authorized app owner with Forge CLI login or through the protected `forge-pilot` environment. Keep the token in the credential store or secret manager.
2. Run `forge whoami` and `forge site provision`. Record the returned site hostname and verify access to Jira, Confluence and Rovo in that site before installation.
3. Confirm the Forge app ID belongs to the authorized development app. For a new app, register it under the authorized account and record the generated app ID as deployment configuration. Configure an isolated HTTPS remote at the candidate revision, a synthetic organization, and the least-privileged database role. Run the pilot preflight from the exact CI-verified revision via [forge-pilot.yml](../../.github/workflows/forge-pilot.yml). Review its remote identity, unauthenticated read checks and deployment result.
4. From `forge/` with the configured development app ID, run `forge install --demo-site --environment development --product jira` and `forge install --demo-site --environment development --product confluence`. Verify both with `forge install list`. Bind the actual installation IDs, authorized test users and evidence fixtures to the isolated remote. Record the module versions and a non-secret deployment reference.
5. Keep the judge delivery gate separate from developer installation. Test the organizer-required installer link and onboarding with an independent judge-like account. The current remote uses explicit installation and identity bindings. Establish that onboarding works without exposing secrets, using production data, or weakening those bindings.

## Live acceptance record

Record the commit SHA, CI run, app version, demo site, exercise timestamps and redacted outcome for each row.

| Gate | Evidence to collect |
| --- | --- |
| Integrity | Compare the original SHA-256 to the linked receipt in Jira and Confluence. Verify the altered original is rejected. |
| Chain of custody | Show creation, linkage and verification events ordered against the same receipt and attributed to the correct actors. |
| Access control | Verify mapped users succeed, unmapped users are denied and denied responses disclose no evidence details. |
| Tenant isolation | Use a second authorized synthetic tenant or approved isolated fixture, then verify that a request for the other tenant's known receipt fails. Record the actual identity contexts used. |
| Audit logging | Check persisted actor, tenant, action, timestamp and outcome against live requests. Verify denial and repeated request behavior. |
| Rovo | Confirm the site's Rovo availability separately. Award integration credit only when an actual supported Rovo feature is installed and exercised end to end. |

## Submission and bonuses

- [ ] Verify Devpost registration, category, entrant eligibility and third-party rights.
- [ ] Verify the working installation link, application description and English configuration guide.
- [ ] Record the public English YouTube demo under five minutes after live acceptance.
- [ ] Freeze the tested SHA, retain CI and live receipts, and verify judge access for the judging window.
- [ ] Complete the Devpost submission before the deadline and retain the submission confirmation.

The current Jira issue panel and Confluence macro do not establish any Rovo, Rovo MCP, Teamwork Graph or Marketplace bonus. Site provisioning alone does not establish any of those bonuses. Reassess only when a feature serves the evidence workflow and has live acceptance evidence.
