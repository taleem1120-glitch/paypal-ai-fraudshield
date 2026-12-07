# FraudShield Enterprise X — independent acceptance handoff, 2026-12-07

**HOLD commercial GA.** This packet prepares external validation, not a certificate or judge score. The exact tested internal candidate is `b0a82c9506a49c65a2b01d0a97d1c266c5118e2f`. The deployed Railway pilot remains the earlier pinned image; do not use its results as evidence that this candidate is deployed.

## Reproducible internal evidence
- [Exact CI run 47854295514](https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47854295514): 249 Python and 19 Forge tests passed; locked dependency audits reported no known findings; runtime container and Trivy HIGH/CRITICAL gate passed.
- 120/120 locally signed ASGI reads, 181.928 requests/s, P95 27.222 ms, four workers, mocked OIDC and disposable PostgreSQL. Not genuine Auth0 or WAN performance.
- 576 synthetic paired requests: median paired throughput +26.99%; P95 22.479 to 23.138 ms. Not an SLA.
- Nine packaged HTTP boundary checks; unchanged row counts for rejected requests.
- GitHub artifact ID 16073964212; provider-reported ZIP SHA-256 and expiry in `docs/evidence/candidate-20261207.json`. The verifier is a new helper; provider metadata is not independent archive inspection. Download before expiry, retain original privately, and independently check the repository's actual run metadata.

Reviewer with repository read access can download the ZIP via the run page and execute:
```sh
python scripts/verify_candidate_evidence.py /path/to/downloaded.zip docs/evidence/candidate-20261207.json
```
No archive extraction, network access, credentials, or private case records are needed. The helper is not a security audit; a passing result does not establish source provenance, completeness of scanning, or live acceptance.

## Five outstanding gates and proof required

1. **Live Forge:** actual distinct authorized account, same synthetic receipt after reload, separate audit subject and one signed unmapped denial without added verification events. Single investigator and published Confluence page already verified on older pilot. Check licensing and scope before an invitation; no administrative access or payment.
2. **Auth0:** authorized test user signs in via an approved existing client with organization and API audience configured. Use Authorization Code + PKCE if supported; tokens remain in the approved client, not email or chat. Verify positive case read, incorrect audience/organization, expired and unmapped identity denial in the approved isolated environment. Record status and timestamps only; local JWT fixtures do not replace this step.
3. **Fraud efficacy:** data owner provides authorized de-identified representative historical transactions, contemporaneous USD amount and indicators, mature independent fraud/legitimate labels and actual label-availability times. Use offline chronological protocol in ENTERPRISE-RISK-EVALUATION.md; preserve unknowns, no raw data in repo, no model promotion on synthetic evidence. Research candidates rejected when recall/precision tradeoffs failed.
4. **Independent assessment:** written scoped authorization for synthetic disposable environment; reviewer verifies exact candidate and evidence, reproduces tests and supplies findings, severity, scope and retest record. No penetration testing of live services without separate authorization.
5. **Commercial:** pin final tested image, verify exact running revision in approved staging, authenticated load and recovery exercise, documented resource/billing limits, incident response, retention, onboarding and explicit customer acceptance criteria. Pilot only; one organization per deployment. No unapproved charges or production changes.

Review state remains HOLD. This document is an internal handoff, not a claim that any external gate is closed.
