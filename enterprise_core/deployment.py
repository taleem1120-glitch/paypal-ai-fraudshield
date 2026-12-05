"""Check the database actually used by the hosted evidence API at startup."""
from sqlalchemy import text

TABLES = {"investigation_cases", "tenant_memberships", "case_evidence",
          "transaction_receipts", "audit_events"}


def validate_runtime_database(engine):
    if engine.dialect.name != "postgresql":
        raise RuntimeError("The hosted evidence API requires PostgreSQL.")
    with engine.connect() as connection:
        privileged = connection.scalar(text("""
            SELECT EXISTS (
                SELECT FROM pg_catalog.pg_roles r
                WHERE pg_catalog.pg_has_role(current_user, r.oid, 'MEMBER')
                  AND (r.rolsuper OR r.rolbypassrls OR r.rolcreaterole OR r.rolcreatedb)
            ) OR pg_catalog.has_schema_privilege('public', 'CREATE')
        """))
        if privileged:
            raise RuntimeError("Configure a restricted database runtime role.")
        rows = connection.execute(text("""
            SELECT c.relname, c.relrowsecurity AND c.relforcerowsecurity
                AND pg_catalog.row_security_active(c.oid)
                AND NOT pg_catalog.pg_has_role(current_user, c.relowner, 'MEMBER')
                AND NOT pg_catalog.has_table_privilege(c.oid, 'TRUNCATE')
                AND pg_catalog.has_table_privilege(c.oid, 'SELECT') AS protected
            FROM pg_catalog.pg_class c
            WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r'
              AND pg_catalog.pg_table_is_visible(c.oid)
        """))
        protected = {row.relname for row in rows if row.protected}
        if not TABLES <= protected:
            raise RuntimeError("Required tenant tables or row security are unavailable.")
        can_manage_members = connection.scalar(text("""
            SELECT has_any_column_privilege('public.tenant_memberships', 'INSERT, UPDATE')
                OR has_table_privilege('public.tenant_memberships', 'DELETE')
        """))
        if can_manage_members:
            raise RuntimeError("Runtime membership access must be read-only.")
        mutable_evidence = connection.scalar(text("""
            SELECT EXISTS (
                SELECT FROM pg_catalog.pg_class c
                WHERE c.relnamespace = 'public'::regnamespace
                  AND c.relname IN ('case_evidence', 'transaction_receipts', 'audit_events')
                  AND (pg_catalog.has_any_column_privilege(c.oid, 'UPDATE')
                       OR pg_catalog.has_table_privilege(c.oid, 'DELETE'))
            )
        """))
        if mutable_evidence:
            raise RuntimeError("Runtime evidence, receipts and audit events must be append-only.")
        if connection.scalar(text("""
            SELECT pg_catalog.has_table_privilege('public.investigation_cases', 'DELETE')
        """)):
            raise RuntimeError("Runtime case deletion must be prohibited.")
        # A database missing migration 006 must never be accepted by a hosted API.
        # Check validation and semantics, not merely the constraint name.
        digest_protected = connection.scalar(text("""
            SELECT EXISTS (
                SELECT FROM pg_catalog.pg_constraint
                WHERE conrelid = 'public.case_evidence'::regclass
                  AND conname = 'case_evidence_payload_sha256'
                  AND contype = 'c' AND convalidated
                  AND pg_catalog.pg_get_expr(conbin, conrelid) = :expected
            )
        """), {"expected": "((digest)::text = encode(sha256(payload), 'hex'::text))"})
        if not digest_protected:
            raise RuntimeError("Required validated SHA-256 evidence constraint is unavailable.")
        # Check assignment schema as well as required security migrations.
        connection.execute(text("SELECT assigned_subject FROM investigation_cases LIMIT 0"))
