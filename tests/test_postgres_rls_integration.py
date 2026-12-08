"""Real PostgreSQL RLS integration tests.

The CI job supplies an admin URL for schema/role setup and a separate
non-owner application URL. SQLite tests do not prove PostgreSQL RLS behavior.
"""
import os
import unittest
from pathlib import Path
from uuid import uuid4

import psycopg
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from enterprise_core.authorization import AuthorizationDenied, authorize_tenant
from enterprise_core.cases import create_case, get_case, list_cases
from enterprise_core.models import InvestigationCase


ADMIN_URL = os.environ.get("FRAUDSHIELD_TEST_POSTGRES_ADMIN_URL")
APP_URL = os.environ.get("FRAUDSHIELD_TEST_POSTGRES_APP_URL")


@unittest.skipUnless(ADMIN_URL and APP_URL, "PostgreSQL integration URLs are not configured")
class PostgreSQLRLSTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
            conn.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'fraudshield_app') THEN
                        CREATE ROLE fraudshield_app LOGIN PASSWORD 'fraudshield_test_password'
                            NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
                    END IF;
                END
                $$;
            """)
            for migration_path in sorted(Path("enterprise_core/migrations").glob("*.sql")):
                conn.execute(migration_path.read_text())
            conn.execute("GRANT CONNECT ON DATABASE fraudshield_test TO fraudshield_app")
            conn.execute("GRANT USAGE ON SCHEMA public TO fraudshield_app")
            conn.execute("""
                GRANT SELECT, INSERT, UPDATE
                ON investigation_cases TO fraudshield_app
            """)
            conn.execute("REVOKE DELETE ON investigation_cases FROM fraudshield_app")
            conn.execute("REVOKE UPDATE, DELETE ON audit_events FROM fraudshield_app")
            conn.execute("GRANT SELECT, INSERT ON case_evidence, transaction_receipts, audit_events TO fraudshield_app")
            conn.execute("GRANT SELECT ON tenant_memberships TO fraudshield_app")
        sqlalchemy_app_url = APP_URL.replace("postgresql://", "postgresql+psycopg://", 1)
        cls.engine = create_engine(sqlalchemy_app_url, pool_pre_ping=True, future=True)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()

    def setUp(self):
        self.session = Session(self.engine, expire_on_commit=False)
        self.tenant_a = str(uuid4())
        self.tenant_b = str(uuid4())
        self.subject = "integration-user-" + str(uuid4())
        with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
            conn.execute(
                "INSERT INTO tenant_memberships (id, tenant_id, subject_id, role, active) "
                "VALUES (%s, %s, %s, %s, true)",
                (str(uuid4()), self.tenant_a, self.subject, "investigator"),
            )

    def tearDown(self):
        self.session.rollback()
        self.session.close()
        # The test database is disposable. TRUNCATE is intentionally used by
        # the privileged fixture cleanup because audit_events rejects DELETE.
        # This preserves the production append-only invariant under test.
        with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
            conn.execute("TRUNCATE TABLE transaction_receipts, case_evidence, audit_events, investigation_cases")
            conn.execute(
                "DELETE FROM tenant_memberships WHERE tenant_id IN (%s, %s)",
                (self.tenant_a, self.tenant_b),
            )

    def test_case_assignment_under_read_only_membership_grants(self):
        from enterprise_core import secure_cases
        from enterprise_core.authentication import VerifiedPrincipal
        from enterprise_core.deployment import validate_runtime_database

        validate_runtime_database(self.engine)
        assignee = "assignee-" + str(uuid4())
        outsider = "outsider-" + str(uuid4())
        viewer = "viewer-" + str(uuid4())
        with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
            for tenant, subject, role in (
                (self.tenant_a, assignee, "investigator"),
                (self.tenant_b, outsider, "investigator"),
                (self.tenant_a, viewer, "viewer"),
            ):
                conn.execute(
                    "INSERT INTO tenant_memberships (id, tenant_id, subject_id, role, active) "
                    "VALUES (%s, %s, %s, %s, true)",
                    (str(uuid4()), tenant, subject, role),
                )
        principal = VerifiedPrincipal(self.subject, "test", "test")
        assigned_principal = VerifiedPrincipal(assignee, "test", "test")
        with Session(self.engine) as session, session.begin():
            case_id = secure_cases.create_case(
                session, principal=principal, tenant_id=self.tenant_a,
                title="Read-only membership assignment").id
        for _ in range(2):
            with Session(self.engine) as session, session.begin():
                self.assertEqual(secure_cases.assign_case(
                    session, principal=principal, tenant_id=self.tenant_a,
                    case_id=case_id, assignee=assignee), assignee)
        for invalid in (outsider, viewer, "unprovisioned"):
            with self.assertRaises(ValueError):
                with Session(self.engine) as session, session.begin():
                    secure_cases.assign_case(session, principal=principal,
                        tenant_id=self.tenant_a, case_id=case_id, assignee=invalid)
        with Session(self.engine) as session, session.begin():
            self.assertEqual(secure_cases.get_case(session, principal=assigned_principal,
                tenant_id=self.tenant_a, case_id=case_id).assigned_subject, assignee)
            events = secure_cases.list_case_events(session, principal=principal,
                tenant_id=self.tenant_a, case_id=case_id)
            self.assertEqual(sum(event.event_type == "case.assigned" for event in events), 1)
        with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
            conn.execute("UPDATE tenant_memberships SET active=false WHERE tenant_id=%s AND subject_id=%s",
                         (self.tenant_a, assignee))
        with self.assertRaises(AuthorizationDenied):
            with Session(self.engine) as session, session.begin():
                secure_cases.get_case(session, principal=assigned_principal,
                    tenant_id=self.tenant_a, case_id=case_id)
        with self.assertRaises(ValueError):
            with Session(self.engine) as session, session.begin():
                secure_cases.assign_case(session, principal=principal,
                    tenant_id=self.tenant_a, case_id=case_id, assignee=assignee)
        validate_runtime_database(self.engine)

    def test_concurrent_case_mutations_preserve_single_audit_transition(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from enterprise_core import secure_cases
        from enterprise_core.authentication import VerifiedPrincipal

        principal = VerifiedPrincipal(self.subject, "test", "test")
        with Session(self.engine) as session, session.begin():
            case_id = secure_cases.create_case(
                session, principal=principal, tenant_id=self.tenant_a,
                title="Concurrent mutation regression").id

        def run_wave(operation):
            barrier = Barrier(4)

            def worker(_):
                with Session(self.engine) as session, session.begin():
                    session.execute(text("SET LOCAL statement_timeout = '10s'"))
                    session.execute(text("SET LOCAL lock_timeout = '5s'"))
                    barrier.wait(timeout=10)
                    return operation(session)

            with ThreadPoolExecutor(max_workers=4) as executor:
                return list(executor.map(worker, range(4)))

        def assign(session):
            return secure_cases.assign_case(
                session, principal=principal, tenant_id=self.tenant_a,
                case_id=case_id, assignee=self.subject)

        self.assertEqual(run_wave(assign), [self.subject] * 4)

        def close(session):
            try:
                secure_cases.transition_case(
                    session, principal=principal, tenant_id=self.tenant_a,
                    case_id=case_id, new_status="closed")
                return "closed"
            except ValueError as exc:
                if str(exc) != "Invalid case status transition.":
                    raise
                return "rejected"

        outcomes = run_wave(close)
        self.assertEqual(outcomes.count("closed"), 1)
        self.assertEqual(outcomes.count("rejected"), 3)
        with Session(self.engine) as session, session.begin():
            case = secure_cases.get_case(session, principal=principal,
                tenant_id=self.tenant_a, case_id=case_id)
            self.assertEqual(case.status, "closed")
            self.assertEqual(case.assigned_subject, self.subject)
            events = secure_cases.list_case_events(session, principal=principal,
                tenant_id=self.tenant_a, case_id=case_id)
            self.assertEqual(sum(e.event_type == "case.assigned" for e in events), 1)
            self.assertEqual(sum(e.event_type == "case.status_changed" for e in events), 1)

    def test_hosted_runtime_accepts_restricted_role_and_refuses_owner(self):
        from enterprise_core.deployment import validate_runtime_database
        validate_runtime_database(self.engine)
        owner = create_engine(ADMIN_URL.replace("postgresql://", "postgresql+psycopg://", 1))
        try:
            with self.assertRaisesRegex(RuntimeError, "restricted"):
                validate_runtime_database(owner)
        finally:
            owner.dispose()

    def test_hosted_runtime_refuses_membership_column_writes(self):
        from enterprise_core.deployment import validate_runtime_database
        with psycopg.connect(ADMIN_URL, autocommit=True) as owner:
            owner.execute("GRANT UPDATE(role) ON tenant_memberships TO fraudshield_app")
            try:
                with self.assertRaisesRegex(RuntimeError, "read-only"):
                    validate_runtime_database(self.engine)
            finally:
                owner.execute("REVOKE UPDATE(role) ON tenant_memberships FROM fraudshield_app")

    def test_hosted_runtime_rejects_mutable_evidence_privileges(self):
        from enterprise_core.deployment import validate_runtime_database
        for table, grant in (
            ("case_evidence", "UPDATE(actor_id)"),
            ("case_evidence", "DELETE"),
            ("transaction_receipts", "UPDATE(digest)"),
            ("transaction_receipts", "DELETE"),
            ("audit_events", "UPDATE(actor_id)"),
            ("audit_events", "DELETE"),
        ):
            with self.subTest(table=table, grant=grant):
                with psycopg.connect(ADMIN_URL, autocommit=True) as owner:
                    owner.execute(f"GRANT {grant} ON {table} TO fraudshield_app")
                    try:
                        with self.assertRaisesRegex(RuntimeError, "append-only"):
                            validate_runtime_database(self.engine)
                    finally:
                        owner.execute(f"REVOKE {grant} ON {table} FROM fraudshield_app")
                validate_runtime_database(self.engine)

    def test_hosted_runtime_rejects_case_deletion_privilege(self):
        from enterprise_core.deployment import validate_runtime_database
        with psycopg.connect(ADMIN_URL, autocommit=True) as owner:
            owner.execute("GRANT DELETE ON investigation_cases TO fraudshield_app")
            try:
                with self.assertRaisesRegex(RuntimeError, "case deletion"):
                    validate_runtime_database(self.engine)
            finally:
                owner.execute("REVOKE DELETE ON investigation_cases FROM fraudshield_app")
        validate_runtime_database(self.engine)

    def test_rls_hides_other_tenant_rows_even_when_query_is_unscoped(self):
        case = create_case(
            self.session, tenant_id=self.tenant_a, actor_id="integration-test",
            title="Tenant A protected case",
        )
        self.session.commit()
        self.session.execute(
            text("SELECT set_config('app.tenant_id', :tenant, true)"),
            {"tenant": self.tenant_b},
        )
        visible = self.session.scalar(
            text("SELECT id FROM investigation_cases WHERE id = :case_id"),
            {"case_id": case.id},
        )
        self.assertIsNone(visible)

    def test_rls_rejects_cross_tenant_insert(self):
        self.session.execute(
            text("SELECT set_config('app.tenant_id', :tenant, true)"),
            {"tenant": self.tenant_a},
        )
        self.session.add(InvestigationCase(
            tenant_id=self.tenant_b, title="Must be blocked",
            description="", status="open", version=1,
        ))
        with self.assertRaises(DBAPIError):
            self.session.flush()
        self.session.rollback()

    def test_service_lookup_remains_tenant_scoped_on_postgres(self):
        case = create_case(
            self.session, tenant_id=self.tenant_a, actor_id="integration-test",
            title="Tenant A lookup",
        )
        self.session.commit()
        self.assertIsNone(get_case(self.session, tenant_id=self.tenant_b, case_id=case.id))
        self.assertEqual(list_cases(self.session, tenant_id=self.tenant_b), [])

    def test_membership_authorization_works_through_non_owner_role(self):
        context = authorize_tenant(
            self.session, verified_subject_id=self.subject,
            requested_tenant_id=self.tenant_a, permission="cases.update_status",
        )
        self.assertEqual(context.tenant_id, self.tenant_a)
        self.assertEqual(context.role, "investigator")

    def test_membership_rls_and_missing_membership_deny_cross_tenant(self):
        with self.assertRaises(AuthorizationDenied):
            authorize_tenant(
                self.session, verified_subject_id=self.subject,
                requested_tenant_id=self.tenant_b, permission="cases.read",
            )

    def test_membership_rls_blocks_unscoped_cross_tenant_read(self):
        self.session.execute(
            text("SELECT set_config('app.tenant_id', :tenant, true)"),
            {"tenant": self.tenant_b},
        )
        rows = self.session.scalars(
            text("SELECT subject_id FROM tenant_memberships WHERE subject_id = :subject"),
            {"subject": self.subject},
        ).all()
        self.assertEqual(rows, [])

    def test_evidence_parallel_retry_custody_rls_and_immutability(self):
        from concurrent.futures import ThreadPoolExecutor
        from audit_reporting import create_audit_report, export_audit_json
        from enterprise_core import evidence
        from enterprise_core.authentication import VerifiedPrincipal
        principal = VerifiedPrincipal(self.subject, "test", "test")
        case = create_case(self.session, tenant_id=self.tenant_a, actor_id=self.subject, title="Intake")
        self.session.commit()
        raw = export_audit_json(create_audit_report({}, 0, False, 0, "low", "review", [])).encode()

        def preserve(_):
            with Session(self.engine) as session, session.begin():
                return evidence.preserve(session, principal, self.tenant_a, case.id, raw)

        with ThreadPoolExecutor(max_workers=4) as pool:
            receipts = list(pool.map(preserve, range(12)))
        self.assertTrue(all(r == receipts[0] for r in receipts))
        self.assertEqual(evidence.retrieve(self.session, principal, self.tenant_a, case.id,
                                           receipts[0]["sha256"]), raw)
        count = self.session.scalar(text("SELECT count(*) FROM audit_events WHERE object_id=:id "
                                         "AND event_type='evidence.preserved'"), {"id":case.id})
        self.assertEqual(count, 1)
        with self.assertRaises(DBAPIError):
            self.session.execute(text("UPDATE case_evidence SET actor_id='replacement'"))
        self.session.rollback()
        self.session.execute(text("SELECT set_config('app.tenant_id', :tenant, true)"),
                             {"tenant":self.tenant_b})
        self.assertEqual(self.session.scalar(text("SELECT count(*) FROM case_evidence")),0)

    def test_concurrent_pilot_setup_returns_one_case_and_original(self):
        from concurrent.futures import ThreadPoolExecutor
        from unittest.mock import patch
        from enterprise_core.authentication import VerifiedPrincipal
        from enterprise_core.pilot_case import open_pilot_case

        principal = VerifiedPrincipal(self.subject, "test", "test")

        def open_sample(_):
            with Session(self.engine) as session, session.begin():
                return open_pilot_case(session, principal, self.tenant_a)

        with patch.dict(os.environ, {"FRAUDSHIELD_PILOT_TENANT_ID":self.tenant_a}):
            with ThreadPoolExecutor(max_workers=4) as pool:
                receipts = list(pool.map(open_sample, range(12)))
        self.assertTrue(all(receipt == receipts[0] for receipt in receipts))
        self.session.execute(text("SELECT set_config('app.tenant_id', :tenant, true)"),
                             {"tenant":self.tenant_a})
        events = self.session.scalars(text("SELECT event_type FROM audit_events WHERE object_id=:id"),
                                      {"id":receipts[0]["case_id"]}).all()
        self.assertCountEqual(events, ["case.created","evidence.preserved"])


    def test_transaction_receipt_conflict_is_atomic_and_tenant_scoped(self):
        from audit_reporting import create_audit_report, export_audit_json
        from enterprise_core import evidence
        from enterprise_core.authentication import VerifiedPrincipal
        principal = VerifiedPrincipal(self.subject, "test", "test")
        case = create_case(self.session, tenant_id=self.tenant_a, actor_id=self.subject,
                           title="Receipt atomicity")
        self.session.commit()
        request_id = str(uuid4())
        original = export_audit_json(create_audit_report({}, 0, False, 0, "low", "review", [])).encode()
        changed = export_audit_json(create_audit_report({}, 1, False, 0, "low", "review", [])).encode()
        self.assertNotEqual(original, changed)
        with Session(self.engine) as session, session.begin():
            receipt = evidence.record_transaction(session, principal, self.tenant_a, case.id,
                                                  request_id, original)
        with Session(self.engine) as session, session.begin():
            self.assertEqual(evidence.record_transaction(session, principal, self.tenant_a,
                             case.id, request_id, original), receipt)
        with self.assertRaises(evidence.RequestConflict):
            with Session(self.engine) as session, session.begin():
                evidence.record_transaction(session, principal, self.tenant_a, case.id,
                                            request_id, changed)
        with Session(self.engine) as session, session.begin():
            self.assertEqual(evidence.retrieve(session, principal, self.tenant_a, case.id,
                                               receipt["sha256"]), original)
            self.assertEqual(session.scalar(text("SELECT count(*) FROM case_evidence")), 1)
            self.assertEqual(session.scalar(text("SELECT count(*) FROM transaction_receipts")), 1)
            self.assertEqual(session.scalar(text("SELECT count(*) FROM audit_events "
                "WHERE event_type='evidence.preserved'")), 1)
        for statement in ("UPDATE transaction_receipts SET digest=digest",
                          "DELETE FROM transaction_receipts",
                          "DELETE FROM case_evidence"):
            with self.assertRaises(DBAPIError):
                with Session(self.engine) as session, session.begin():
                    session.execute(text("SELECT set_config('app.tenant_id', :tenant, true)"),
                                    {"tenant": self.tenant_a})
                    session.execute(text(statement))
        with Session(self.engine) as session, session.begin():
            session.execute(text("SELECT set_config('app.tenant_id', :tenant, true)"),
                            {"tenant": self.tenant_b})
            self.assertEqual(session.scalar(text("SELECT count(*) FROM transaction_receipts")), 0)
            self.assertEqual(session.scalar(text("SELECT count(*) FROM case_evidence")), 0)
            self.assertEqual(session.scalar(text("SELECT count(*) FROM audit_events")), 0)


    def test_bounded_concurrent_transaction_intake(self):
        from concurrent.futures import ThreadPoolExecutor
        from time import perf_counter
        import hashlib
        import json
        from audit_reporting import create_audit_report, export_audit_json
        from enterprise_core import evidence
        from enterprise_core.authentication import VerifiedPrincipal

        principal = VerifiedPrincipal(self.subject, "test", "test")
        case = create_case(self.session, tenant_id=self.tenant_a,
                           actor_id=self.subject, title="Concurrent synthetic intake")
        self.session.commit()
        case_id = case.id
        # 24 unique requests, each submitted twice concurrently. All bytes fictional.
        items = [(str(uuid4()), export_audit_json(create_audit_report(
            {}, i, False, 0, "low", "review", [])).encode()) for i in range(24)]
        self.assertEqual(len({hashlib.sha256(raw).hexdigest() for _,raw in items}),24)
        def submit(item):
            key, raw = item
            start = perf_counter()
            with Session(self.engine) as session, session.begin():
                session.execute(text("SET LOCAL statement_timeout = '10s'"))
                receipt = evidence.record_transaction(session, principal, self.tenant_a,
                                                       case_id, key, raw)
            return key, receipt, perf_counter()-start
        start = perf_counter()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(submit, items + list(reversed(items))))
        elapsed = perf_counter()-start
        expected = {key:hashlib.sha256(raw).hexdigest() for key,raw in items}
        for key,receipt,_ in results:
            self.assertEqual(receipt["sha256"],expected[key])
            self.assertEqual(receipt["case_id"],case_id)
        # Conflicting payloads for the same NEW key: exactly one wins; the loser
        # rolls back its tentative evidence and custody event in the same transaction.
        key = str(uuid4())
        alternatives = [export_audit_json(create_audit_report(
            {}, i, False, 0, "high", "review", [])).encode() for i in (90,95)]
        from audit_verification import verify_uploaded_audit
        self.assertTrue(all(verify_uploaded_audit(raw)[0] for raw in alternatives))
        self.assertTrue(all(verify_uploaded_audit(raw)[0] for _,raw in items))
        def contend(raw):
            try:
                return submit((key,raw))[1]["sha256"]
            except evidence.RequestConflict:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(contend,alternatives))
        self.assertEqual(sum(x is not None for x in outcomes),1)
        winner = next(x for x in outcomes if x is not None)
        winner_raw = next(raw for raw in alternatives if hashlib.sha256(raw).hexdigest()==winner)
        with Session(self.engine) as session, session.begin():
            self.assertEqual(evidence.retrieve(session,principal,self.tenant_a,case_id,winner),winner_raw)
            self.assertEqual(session.scalar(text("SELECT count(*) FROM transaction_receipts")),25)
            self.assertEqual(session.scalar(text("SELECT count(*) FROM case_evidence")),25)
            self.assertEqual(session.scalar(text("SELECT count(*) FROM audit_events WHERE event_type='evidence.preserved'")),25)
            for _,raw in items:
                digest=hashlib.sha256(raw).hexdigest()
                self.assertEqual(evidence.retrieve(session,principal,self.tenant_a,case_id,digest),raw)
        durations=sorted(x[2]*1000 for x in results)
        import math
        print("FRAUDSHIELD_CONCURRENT_INTAKE "+json.dumps({
            "requests":len(results),"workers":4,"unique_requests":24,
            "elapsed_seconds":round(elapsed,6),"requests_per_second":round(len(results)/elapsed,3),
            "p50_ms":round(durations[math.ceil(.5*len(durations))-1],3),
            "p95_ms":round(durations[math.ceil(.95*len(durations))-1],3),
            "max_ms":round(durations[-1],3),"conflict_rollback_passed":True,
            "scope":"synthetic local PostgreSQL service calls; not HTTP or production SLA"
        },sort_keys=True),flush=True)

    def test_multitenant_repeated_load_preserves_isolation_and_receipts(self):
        """Bounded synthetic workload on disposable PostgreSQL, not an HTTP SLA."""
        from concurrent.futures import ThreadPoolExecutor
        from hashlib import sha256
        from math import ceil
        from time import perf_counter
        import json
        import random
        from audit_reporting import create_audit_report, export_audit_json
        from enterprise_core import evidence
        from enterprise_core.authentication import VerifiedPrincipal

        subject_b = "integration-user-" + str(uuid4())
        with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
            conn.execute(
                "INSERT INTO tenant_memberships (id, tenant_id, subject_id, role, active) "
                "VALUES (%s, %s, %s, %s, true)",
                (str(uuid4()), self.tenant_b, subject_b, "investigator"),
            )
        tenants = (self.tenant_a, self.tenant_b)
        subjects = (self.subject, subject_b)
        principals = [VerifiedPrincipal(subject, "test", "test") for subject in subjects]
        case_ids = []
        for tenant, subject in zip(tenants, subjects):
            with Session(self.engine) as session, session.begin():
                case_ids.append(create_case(session, tenant_id=tenant, actor_id=subject,
                                            title="Synthetic multi-tenant load").id)
        rng = random.Random(20261208)
        expected = [{}, {}]
        all_ms = []
        wave_metrics = []
        overall_start = perf_counter()

        def submit(item):
            index, key, raw = item
            start = perf_counter()
            with Session(self.engine) as session, session.begin():
                session.execute(text("SET LOCAL statement_timeout = '10s'"))
                receipt = evidence.record_transaction(session, principals[index], tenants[index],
                                                      case_ids[index], key, raw)
                self.assertEqual(receipt["sha256"], sha256(raw).hexdigest())
                self.assertEqual(receipt["case_id"], case_ids[index])
            return (perf_counter() - start) * 1000

        with ThreadPoolExecutor(max_workers=8) as pool:
            for wave in range(8):
                items = []
                # Reuse the same request UUID across both tenants; bytes differ.
                for _ in range(16):
                    key = str(uuid4())
                    for index in range(2):
                        raw = export_audit_json(create_audit_report(
                            {"Source": "Synthetic demonstration"}, 0, False, 0,
                            "low", "review", [])).encode()
                        expected[index][key] = raw
                        items.append((index, key, raw))
                work = items + list(items)
                rng.shuffle(work)
                start = perf_counter()
                times = sorted(pool.map(submit, work))
                seconds = perf_counter() - start
                all_ms.extend(times)
                wave_metrics.append({"wave": wave + 1, "requests": len(times),
                                     "elapsed_seconds": round(seconds, 6),
                                     "p95_ms": round(times[ceil(.95 * len(times)) - 1], 3)})
                # Exercise cross-tenant read after every wave on pooled connections.
                for index in range(2):
                    other = 1 - index
                    raw = next(iter(expected[other].values()))
                    with self.assertRaises(LookupError):
                        with Session(self.engine) as session, session.begin():
                            evidence.retrieve(session, principals[index], tenants[index],
                                              case_ids[other], sha256(raw).hexdigest())
        total_seconds = perf_counter() - overall_start
        self.assertEqual(len(all_ms), 512)
        for index in range(2):
            with Session(self.engine) as session, session.begin():
                # Every original must still match, not just a sample.
                for raw in expected[index].values():
                    self.assertEqual(evidence.retrieve(
                        session, principals[index], tenants[index], case_ids[index],
                        sha256(raw).hexdigest()), raw)
                self.assertEqual(session.scalar(text("SELECT count(*) FROM transaction_receipts")), 128)
                self.assertEqual(session.scalar(text("SELECT count(*) FROM case_evidence")), 128)
                self.assertEqual(session.scalar(text(
                    "SELECT count(*) FROM audit_events WHERE event_type='evidence.preserved'")), 128)
        ordered = sorted(all_ms)
        print("FRAUDSHIELD_MULTITENANT_LOAD " + json.dumps({
            "requests": len(ordered), "unique_per_tenant": 128, "tenants": 2,
            "workers": 8, "waves": wave_metrics, "cross_tenant_denials": 16,
            "originals_verified": 256, "elapsed_seconds": round(total_seconds, 6),
            "p50_ms": round(ordered[ceil(.5 * len(ordered)) - 1], 3),
            "p95_ms": round(ordered[ceil(.95 * len(ordered)) - 1], 3),
            "max_ms": round(ordered[-1], 3),
            "scope": "disposable PostgreSQL service calls; synthetic; not HTTP or production SLA"
        }, sort_keys=True), flush=True)

    def test_runtime_engine_restart_preserves_receipts_and_custody(self):
        from audit_reporting import create_audit_report, export_audit_json
        from enterprise_core import evidence
        from enterprise_core.authentication import VerifiedPrincipal
        principal = VerifiedPrincipal(self.subject, "test", "test")
        case = create_case(self.session, tenant_id=self.tenant_a, actor_id=self.subject,
                           title="Restart durability")
        self.session.commit()
        raw = export_audit_json(create_audit_report({}, 0, False, 0, "low", "review", [])).encode()
        request_id = str(uuid4())
        with Session(self.engine) as session, session.begin():
            receipt = evidence.record_transaction(session, principal, self.tenant_a, case.id,
                                                  request_id, raw)
        self.session.close()
        self.engine.dispose()
        fresh = create_engine(APP_URL.replace("postgresql://", "postgresql+psycopg://", 1),
                              pool_pre_ping=True)
        try:
            with Session(fresh) as session, session.begin():
                self.assertEqual(evidence.record_transaction(session, principal, self.tenant_a,
                                 case.id, request_id, raw), receipt)
                self.assertEqual(evidence.retrieve(session, principal, self.tenant_a, case.id,
                                                   receipt["sha256"]), raw)
                self.assertEqual(session.scalar(text("SELECT count(*) FROM transaction_receipts")), 1)
                self.assertEqual(session.scalar(text("SELECT count(*) FROM audit_events "
                    "WHERE event_type='evidence.preserved'")), 1)
            with Session(fresh) as session, session.begin():
                session.execute(text("SELECT set_config('app.tenant_id', :tenant, true)"),
                                {"tenant": self.tenant_b})
                self.assertEqual(session.scalar(text("SELECT count(*) FROM transaction_receipts")), 0)
        finally:
            fresh.dispose()


    def test_disposable_backup_restore_preserves_evidence_and_rls(self):
        import shutil
        import subprocess
        import tempfile
        from psycopg import sql
        from psycopg.conninfo import conninfo_to_dict, make_conninfo
        from sqlalchemy.engine import make_url
        from audit_reporting import create_audit_report, export_audit_json
        from enterprise_core import evidence
        from enterprise_core.authentication import VerifiedPrincipal

        admin = conninfo_to_dict(ADMIN_URL)
        runtime = make_url(APP_URL.replace("postgresql://", "postgresql+psycopg://", 1))
        self.assertEqual(admin.get("dbname"), "fraudshield_test")
        self.assertEqual(runtime.database, "fraudshield_test")
        self.assertTrue(shutil.which("pg_dump"), "PostgreSQL client tools required")
        self.assertTrue(shutil.which("pg_restore"), "PostgreSQL client tools required")
        principal = VerifiedPrincipal(self.subject, "test", "test")
        case = create_case(self.session, tenant_id=self.tenant_a, actor_id=self.subject,
                           title="Backup verification")
        self.session.commit()
        case_id = case.id
        request_id = str(uuid4())
        raw = export_audit_json(create_audit_report({}, 0, False, 0, "low", "review", [])).encode()
        with Session(self.engine) as session, session.begin():
            receipt = evidence.record_transaction(session, principal, self.tenant_a,
                                                  case_id, request_id, raw)
        database = "fraudshield_restore_" + uuid4().hex
        with tempfile.TemporaryDirectory() as tmp:
            archive = str(Path(tmp) / "synthetic.dump")
            env = dict(os.environ, PGPASSWORD=admin.get("password", ""))
            source = make_conninfo(**{k:v for k,v in admin.items() if k != "password"})
            destination = make_conninfo(source, dbname=database)
            with open(archive, "wb") as stream:
                subprocess.run(["pg_dump", "--format=custom", "--dbname", source],
                               env=env, check=True, timeout=60, stdout=stream, stderr=subprocess.PIPE)
            with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
                conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))
            restored = None
            try:
                with open(archive, "rb") as stream:
                    subprocess.run(["pg_restore", "--exit-on-error", "--dbname", destination],
                                   env=env, check=True, timeout=60, stdin=stream,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                restored = create_engine(runtime.set(database=database), pool_pre_ping=True)
                with Session(restored) as session, session.begin():
                    self.assertEqual(evidence.record_transaction(session, principal, self.tenant_a,
                                     case_id, request_id, raw), receipt)
                    self.assertEqual(evidence.retrieve(session, principal, self.tenant_a,
                                                       case_id, receipt["sha256"]), raw)
                    self.assertEqual(session.scalar(text("SELECT count(*) FROM transaction_receipts")), 1)
                    self.assertEqual(session.scalar(text("SELECT count(*) FROM audit_events "
                        "WHERE event_type='evidence.preserved'")), 1)
                with Session(restored) as session, session.begin():
                    session.execute(text("SELECT set_config('app.tenant_id', :tenant, true)"),
                                    {"tenant":self.tenant_b})
                    for table in ("case_evidence", "transaction_receipts", "audit_events"):
                        self.assertEqual(session.scalar(text("SELECT count(*) FROM " + table)), 0)
                with self.assertRaises(DBAPIError):
                    with Session(restored) as session, session.begin():
                        session.execute(text("SELECT set_config('app.tenant_id', :tenant, true)"),
                                        {"tenant":self.tenant_a})
                        session.execute(text("DELETE FROM case_evidence"))
            finally:
                if restored is not None:
                    restored.dispose()
                with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
                    conn.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(database)))


if __name__ == "__main__":
    unittest.main()
