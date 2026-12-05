# Operational acceptance evidence — 2026-12-05 UTC

Research branch only. Test workflow revision 165b448dc74e3b6b5a78bd3f013b79422abf5348. Application code unchanged; integration tests and workflow updated. Full regression https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47568706588 succeeded: 231 + 12 Python tests; pip check passed.

## Measured bounded workload

- 120 signed evidence HTTP reads, 4 workers, zero errors, identical original bytes, 324.761 requests/s, p50 11.593 ms, p95 15.123 ms, max 27.488 ms. ASGI TestClient with restricted PostgreSQL and real local RSA JWT validation, mocked OIDC discovery. No public network or real Auth0 acceptance.
- 48 concurrent transaction service submissions (24 unique, 4 workers), 366.977 requests/s, p95 18.655 ms; competing payload conflict rolled back, no duplicate evidence or custody events. Service calls, not network HTTP.
- Disposable backup archive 19,579 bytes, backup 0.085279 s, restore plus verification 0.134604 s, one receipt verified and original bytes intact, restored RLS/immutability checks passed. Not production RPO/RTO.
- Scope is a small synthetic workload on GitHub-hosted CI, not a capacity limit, SLA or commercial fraud-accuracy claim.

## Unblocking remaining gates

Confluence: current page search did not find the meeting notes; listing draft pages returned HTTP 400 (unsupported draft status). Existing editor macro verification remains valid; publish the synthetic draft within its intended access scope, then reload and verify. No duplicate page created.

Second investigator: FEX-1 assignable-user query returned one active account only. Actual second authorized test account required. Check current Atlassian plan and seat consequences before invitation; do not invite or modify subscriptions automatically. A local second signed identity already passed and is not a live distinct operator.

Auth0: no matching connector discovered. Use a genuine organization-scoped user login with an approved application and audience, preferably authorization code with PKCE; keep access tokens in the approved client and do not transmit credentials in chat. No fake provider claims or machine-to-machine token as substitute for user acceptance.

Real fraud efficacy: public IEEE-CIS has real transaction provenance but hidden feature meanings; ACM ICAIF 2026 review (https://doi.org/10.1145/3858063.3858860) reports that surveyed public datasets lack observed label-report times. A separate public benchmark may evaluate a separately specified model on available features, with explicitly simulated delay; cannot prove current manual-usd-v1 real fraud efficacy. Obtain authorized representative data from payment partners, never use victim records without authority.

External audit: OSTIF (https://ostif.org/get-an-audit/) offers independent review coordination and may assist with sponsorship for eligible open-source work, but acceptance and full funding are not guaranteed. OpenSSF guidance: https://security-assessments.openssf.org/getting-started/. No external engagement or funding committed. Independent review handoff already prepared.

Commercial promotion remains HOLD pending genuine live identities, published-page persistence, representative efficacy data, independent audit, and sustained hosting/operational acceptance. No paid services, production changes, or contest replacement.

## Published Confluence acceptance — 2026-12-05 UTC

Published Confluence acceptance PASS (single live investigator): page 1638402, version 1, current status, published 2026-12-05T21:40:25.021Z. Independent Confluence API read confirms stored Forge development macro and exact receipt case/digest. Published-view screenshot green original bytes match at 21:41:26.916816Z; Railway POST report-verify HTTP 200, 558 ms at 21:41:26.799364313Z. Neon read-only recomputation confirms unchanged 403-byte payload, digest match; custody events case.created=1, evidence.preserved=1, evidence.verified=5, one distinct actor. Publication and persisted receipt verified; separate second investigator, signed unmapped live user, genuine Auth0, real fraud efficacy and independent audit remain open. No release or deployment changes.

Page: https://taleem1120.atlassian.net/wiki/x/AgAZ. This supersedes the earlier publication blocker above; only the development pilot was tested.
