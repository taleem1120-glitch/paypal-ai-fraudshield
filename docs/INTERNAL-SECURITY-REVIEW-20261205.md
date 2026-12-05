# Internal security review — request and evidence boundary

Scope: research candidate, not the deployed pilot. Tested revision: e5827b058c310c6d26ef792a6761e015602e9a96.

## Findings and changes
- ASGI request boundary: reject duplicate Authorization headers, duplicate Transfer-Encoding headers and simultaneous Content-Length/Transfer-Encoding; reject body overrun against declared length immediately. This is defense in depth, not a claim of wire-level request-smuggling resistance. Railway ingress and HTTP server framing still need separate validation.
- Audit verification: reject noncanonical SHA-256 strings before constant-time comparison; recursive malformed report objects return False rather than propagating a recursion error. This is a content-integrity check, not a signature or authenticity guarantee.
- Added five regression test methods covering those changes, with multiple malformed-input subcases and a valid fragmented request.

## Verification
Previous research baseline: 237 Python tests passed at https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47566485920.
New full regression: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47566993258 — SUCCESS: 230 existing/integration plus 12 risk tests (242 total), including all five new test methods; pip check passed.
Isolated image/dependency scan SUCCESS at https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47567121566 (scan revision 6e7b628cb02a01aa3766e7ac5c5a55062fc00469; same application code; workflow and documentation additions only). Python dependency audit found no known vulnerabilities; Forge 19/19 tests passed and npm high-severity gate passed; Trivy HIGH/CRITICAL gate passed. Local image ID sha256:0409edd85730779c8c7e52258e7b4e0704d48107e1af36fe43cf5fa628abd675; configured user 65532:65532. Evidence artifact 15951654931, archive SHA-256 6e25833865b9e91756052d67c6bf6b45f71c90891d1c34584689ce83209615fa, expires under the 7-day retention setting. Node 20 action deprecation warning remains. No assertion of absence of unknown vulnerabilities or independent review.
No new production exposure, database writes, paid upgrade, or release replacement.

## Remaining assessment boundaries
Independent external penetration test and dependency/container scan of the exact promoted image remain separate gates. Real distinct Atlassian accounts, genuine Auth0 identity, Confluence published-page persistence, and authorized representative labeled fraud data remain required. Do not infer fraud accuracy, commercial readiness, or an overall score from unit test counts.
