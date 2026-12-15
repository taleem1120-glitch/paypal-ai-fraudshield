# Cross-app and Rovo candidate — 2026-12-15

Parent 950ec60d603e37a8c4e41bedfdc76cf76513d719. Add Jira-required and Confluence-optional compatibility under app, following https://developer.atlassian.com/platform/forge/app-compatibility/. The shared installation ID must be verified from the real installation and configured in both existing installation variables. Do not weaken the existing module, environment, actor or tenant checks.

Add a Rovo agent and hosted read-only deterministic comparison action, following https://developer.atlassian.com/platform/forge/manifest-reference/modules/rovo-agent/ and https://developer.atlassian.com/platform/forge/manifest-reference/modules/rovo-action/. No extra dependencies, scopes, external API calls, storage or evidence access. The function compares supplied receipt references; it cannot verify original bytes, custody, source authenticity or fraud. Rovo prompts are not security controls. Only synthetic data for competition validation.

Node 22.16.0 local targeted tests: 15/15 (six new, nine existing). Compare module, handler and test verified against local Git blob IDs before publishing. Actual manifest validation, bundling and Rovo execution must be checked separately. Do not claim a live integration or bonus eligibility yet.

Live blockers: authorized Forge authentication, app registration, demo site, verified shared installation, sustained no-cost HTTPS remote, authorized judge onboarding, and installed end-to-end recording. Keep candidate in isolated branch. No paid service, no live deployment, no production change.
