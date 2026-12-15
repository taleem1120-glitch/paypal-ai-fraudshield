# Dedicated Forge-hosted synthetic demo candidate

Separate branch from the enterprise candidate. The manifest now removes the external HTTPS remote and database dependency. A Forge hosted resolver hashes one bundled, public, fictional checkout fixture and verifies only its fixed receipt. Jira uses a distinct synthetic issue property through current-user Jira permissions. Confluence displays and verifies a supplied synthetic reference. Rovo compares supplied reference strings only. No enterprise data, external API requests, storage backend, enterprise identity mappings, or custody audit. The prior enterprise app and authorization remain unchanged.

Judges could exercise the installed app on their own site without external tenant provisioning if Forge installation and actual module compatibility pass. Verify fixture match and changed digest rejection, product permissions and Rovo reference-only results. This candidate cannot demonstrate the enterprise backend, full chain of custody or customer isolation.

Use a separate registered app ID, confirm billing and no-cost limits before deployment, and revise submission copy/video to reflect this narrower scope. Forge has metered pricing and quotas; no claim of free billing or eligibility for the judging period. No paid usage authorized. Actual Forge installation, external sharing and judge rehearsal still required. The existing resolver 2.0.2 was already in the locked dependency graph; it is declared directly here. CI tests, manifest validation and bundles pending. Do not submit before they pass.

References:
https://developer.atlassian.com/platform/forge/runtime-reference/forge-resolver/
https://developer.atlassian.com/platform/forge/forge-platform-pricing/
https://developer.atlassian.com/platform/forge/distribute-your-apps/
https://codegeist2026.devpost.com/rules
