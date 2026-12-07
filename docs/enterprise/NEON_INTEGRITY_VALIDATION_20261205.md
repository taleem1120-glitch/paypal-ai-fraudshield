# Isolated PostgreSQL integrity validation — 2026-12-05

Scope: PostgreSQL 18 non-default validation branch; synthetic fixtures only; restricted app role. No production or contest branch changes.

Base commit: ac418cb9b8177f782f63247346f9370a4e5441c9. Prior CI run: https://github.com/taleem1120-glitch/paypal-ai-fraudshield/actions/runs/47406293269 (successful, including dependency audit, regression, Forge bundle/manifest, API container and Trivy scan; not evidence for subsequent commits).

## Observations
- Five tables have RLS and FORCE RLS. The owner has BYPASSRLS; application role does not. Runtime must never use owner credentials.
- Before migration, format-valid but content-invalid SHA-256 was accepted. Existing two evidence rows had no hash mismatches.
- Migration 006 applied to isolated database only. Actual restricted-role SQL probe passed after migration, including valid evidence/receipt/audit insertion, cross-tenant read isolation, cross-tenant insert rejection, composite foreign key rejection, append-only update denial, mismatched digest rejection (check violation), duplicate receipt rejection, no-context denial and rollback of both synthetic tenants.
- Reproducible probe: scripts/neon_integrity_probe.sql. Regression added to tests/test_postgres_rls_integration.py. New full CI suite not executed in this session.
- SQL microbenchmark: EXPLAIN ANALYZE count of distinct SHA-256 values for 10,000 short generated strings: 13.470 ms database execution, 0.074 ms planning, single measurement. Not API latency, load test, production throughput, or fraud model evaluation.
- RLS controls trust server-set tenant context; real Auth0 claim mapping and membership authorization need separate end-to-end verification. No production deployment, independent assessment, or live Forge acceptance claimed.

## Hosting decision
Cloudflare Workers Free advertises no card and supports FastAPI, but native Python dependencies, Streamlit, PostgreSQL connectivity and CPU limits require separate compatibility testing. https://www.cloudflare.com/products/workers/ https://developers.cloudflare.com/workers/languages/python/packages/fastapi/ https://developers.cloudflare.com/workers/platform/limits/
Do not migrate or pay for hosting based on this assessment alone.

## Release status
Engineering candidate, not commercially accepted. Keep FEX-1 open until actual Auth0/Forge installation and mapped/unmapped actor acceptance, independent review, authorized real labeled benchmark and operational recovery are evidenced. No secrets or real payment data included.
