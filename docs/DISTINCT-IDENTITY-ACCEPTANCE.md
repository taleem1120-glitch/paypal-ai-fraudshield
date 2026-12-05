# Distinct investigator acceptance and identity boundary

Research revision c4e92a2fb283f0d7a52f8c53934109c7f2d9b204. This is not the currently deployed container.

## Change
Forge account bindings now reject duplicate JSON keys, duplicate audit subjects, invalid identity strings, and empty mappings. A malformed mapping fails closed (503), rather than accepting a valid entry in an ambiguous configuration. This ensures distinct mapped accounts cannot be mistaken for the same audit subject due to aliases in one mapping. It does not establish organizational separation of duties or independently certify the account owner.

## Regression
The new integration test exercises the real JWT decoding and authorization path using locally generated RSA signatures and a mocked signing-key service, with disposable SQLite case and custody data. The existing PostgreSQL suite separately checks database isolation. Test cases include two authorized distinct investigators, same retained original, Confluence verification by the second investigator, signed unmapped account denial, signed viewer denial and malformed mapping rejection. The audit trail must record three verification events from exactly two distinct actors and the original digest must match.

Workflow: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47566485920 — SUCCESS. 225 existing/integration tests including the new distinct-investigator test, plus 12 risk tests passed (237 total); no skips reported; pip check passed.

## Live acceptance still required
1. Keep the validated current pilot unchanged unless a reviewed deployment candidate is explicitly promoted.
2. An actual second authorized Atlassian account must sign in independently; do not share credentials, add unrelated users, or purchase seats. Verify site access and licensing first.
3. Provision a unique server-side account-to-subject binding and active investigator membership in the isolated pilot only. Verify the retained receipt, then inspect distinct audit identities.
4. A real signed unmapped account must receive access denied without creating verification custody events. Do not weaken authentication or spoof a Forge invocation.
5. Auth0 requires an actual token issued for the existing API audience, organization and authorized subject. Offline signed-token tests are not a live Auth0 acceptance. Never send token values in chat or commit credentials.
6. Confluence macro has been verified in the editor; published-page persistence remains unverified.
7. Independent security assessment requires an external reviewer; internal CI is not an independent audit.

No production database change, deployment, paid service, or frozen submission replacement is authorized by this research change.
