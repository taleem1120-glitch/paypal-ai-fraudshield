# Codegeist exact-revision CI preflight — 2026-12-15

Parent 5016f960b0bcb90166ecd11a4792115a82131abc. Both integrated and offline push workflows passed:
49562461671 and 49562461652. The integrated log reports 281 Python
tests OK, 37 JavaScript tests passed, 512 synthetic multi-tenant
service calls, 256 original verifications, 16 cross-tenant denials,
120 signed ASGI requests with zero errors, no Python dependency
findings and a successful HIGH/CRITICAL container scan. Seven
moderate SDK dependency findings remain in npm audit. Esbuild
metafiles showed zero output bytes attributed to the identified five
package paths; actual Forge bundles and deployment are not proven.

The existing manual Forge pilot workflow deploys only from its older
foundation branch. This candidate adds a separate **read-only** job
for engineering/codegeist-final-validation. It accepts a full expected
commit SHA, queries both workflows using read-only repository access,
checks the latest matching push run/attempt, and refuses missing,
pending, failed, ambiguous or wrong-revision evidence. It does not
read Forge secrets or call Forge. The existing deployment job and
branch condition remain unchanged. Actual authorized development
deployment of this candidate still requires a separate approved path.

Nine targeted local tests passed on Python 3.13.5. Both push CI
workflows must run for the new revision; manual dispatch behavior
has not been tested. This is CI evidence, not live acceptance. No
production changes, paid services, credential handling, or deployment.
