# Codegeist development bootstrap and gated candidate deployment

Parent da4cfad65dad5a454f404dd6aa7cc602f7af82e1: both push workflows passed (49569992338, 49569992255). A first-installation dependency cycle was identified: the remote's read-only probe expects 401 before Forge can deploy, but the remote returned 503 for anonymous calls when installation identifiers were not configured yet.

Reject missing or non-Bearer authorization before consulting installation configuration. Bearer requests still fail closed with 503 if required IDs are missing. Signature, issuer, audience, app, module, installation, environment, identity mapping and tenant checks are unchanged. Added HTTP regression coverage for all four Forge operations with unconfigured installation and no signing-key lookup. Tests pending CI.

The existing manually dispatched Forge workflow now has a distinct engineering-branch development job, explicitly opt-in (false by default), dependent on the read-only exact-revision two-workflow gate and using the existing forge-pilot environment. It requires the exact candidate SHA and CLI 16.1.0. Secrets are scoped to the final deployment step. The older foundation-branch deployment path is unchanged. No production deployment, installation, credential creation or actual dispatch was performed.

The protected environment must be verified before dispatch; existence of an environment name alone is not proof of reviewer or branch protections. A live remote must be hosted on an authorized no-cost HTTPS origin and configured safely. Deploy/install still require authorized credentials and subsequent installation bindings. This change does not itself provide judge onboarding, a free host, or production distribution. Do not claim live acceptance until actually exercised.
