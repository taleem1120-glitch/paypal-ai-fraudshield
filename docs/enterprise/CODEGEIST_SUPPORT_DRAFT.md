# Atlassian support draft

Subject: Codegeist 2026 Forge access blocked by missing scoped API token creation control

I am preparing FraudShield Enterprise X for Codegeist 2026. I use Android for account administration and run the Forge CLI in an isolated development environment.

The account holder reports that the **Create API token with scopes** control is missing at https://id.atlassian.com/manage-profile/security/api-tokens while signed in. The development environment uses Forge CLI 16.1.0 and Node.js 24.22.3. Both `forge whoami` and `forge site provision` returned `Not logged in`. Those commands were run without a token. The account-page behavior was reported by the account holder and was not independently reproduced.

Expected result: create a scoped token with **Forge** selected as the app and use it to authenticate the CLI, then provision the official free Rovo-enabled demo site.

Could you confirm whether this account is subject to an organization-level token control or whether another official account page or supported provisioning route is required? Please confirm a mobile-compatible route and whether a genuinely tokenless Forge CLI login option exists. The contest deadline is December 22, 2026 at noon PST.

If requested through private support, I can provide the signed-in account identifier and a redacted screenshot showing the missing control. No token is attached.

## Verified credential routes

- The official getting-started guide specifies a scoped Atlassian API token for Forge. An authorized owner can create it through the mobile browser if the control is available and store it in the protected GitHub environment as FORGE_API_TOKEN with FORGE_EMAIL. This lets a mobile-only operator use GitHub Actions without a local terminal.
- The CLI documents an interactive hidden prompt and `--read-token` for secure input. They use the same scoped token. No tokenless CLI alternative was verified.
- Confirm the actual app ID and HTTPS remote before any deployment. Neither the support draft nor the validation branch authorizes deployment by itself.

References: https://developer.atlassian.com/platform/forge/getting-started/ and https://developer.atlassian.com/platform/forge/cli-reference/login/
