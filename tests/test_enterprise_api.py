import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import jwt
from auth0_api_python import ApiClient
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from audit_reporting import create_audit_report, export_audit_json
from enterprise_core.api import create_app
from enterprise_core.database import initialize_schema, make_engine
from enterprise_core.models import TenantMembership


class EnterpriseAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(cls.key.public_key()))
        cls.jwk.update(kid="test", alg="RS256", use="sig")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tenant = str(uuid4())
        self.issuer = "https://tenant.example/"
        url = "sqlite:///" + str(Path(tmp.name) / "case.db")
        self.enterContext(patch.dict(os.environ, {
            "FRAUDSHIELD_AUTH0_DOMAIN": "tenant.example",
            "FRAUDSHIELD_AUTH0_API_AUDIENCE": "case-api",
            "FRAUDSHIELD_AUTH0_ORGANIZATION": "org_test",
            "FRAUDSHIELD_OIDC_ISSUER": self.issuer,
            "FRAUDSHIELD_DEFAULT_TENANT_ID": self.tenant, "FRAUDSHIELD_DATABASE_URL": url,
        }))
        engine = make_engine()
        initialize_schema(engine)
        with Session(engine) as session:
            for subject, role in [("alice", "investigator"), ("bob", "viewer")]:
                session.add(TenantMembership(tenant_id=self.tenant, subject_id=subject, role=role))
            session.commit()
        engine.dispose()

        async def discovery(url):
            if url == self.issuer + ".well-known/openid-configuration":
                return {"issuer": self.issuer, "jwks_uri": self.issuer + "keys"}
            if url == self.issuer + "keys":
                return {"keys": [self.jwk]}
            raise AssertionError("Unexpected discovery request")

        def offline_client(options):
            options.custom_fetch = discovery
            return ApiClient(options)

        self.enterContext(patch("enterprise_core.api.ApiClient", side_effect=offline_client))
        self.api = self.enterContext(TestClient(create_app()))

    def corrupt_fixture(self, engine, case_id, digest, payload):
        # Fault injection into this test's disposable SQLite database only.
        # Production ORM immutability and PostgreSQL grants remain unchanged.
        from sqlalchemy import update
        from enterprise_core.models import CaseEvidence
        self.assertEqual(engine.dialect.name, "sqlite")
        with engine.begin() as connection:
            result = connection.execute(
                update(CaseEvidence.__table__).where(
                    CaseEvidence.tenant_id == self.tenant,
                    CaseEvidence.case_id == case_id,
                    CaseEvidence.digest == digest,
                ).values(payload=payload)
            )
            self.assertEqual(result.rowcount, 1)

    def headers(self, **overrides):
        now = int(time.time())
        claims = dict(iss=self.issuer, aud="case-api", sub="alice", org_id="org_test",
                      iat=now, exp=now+300)
        token = jwt.encode(claims | overrides, self.key, algorithm="RS256", headers={"kid":"test"})
        return {"Authorization": "Bearer " + token}

    def test_public_health_is_minimal_and_protected_routes_stay_private(self):
        response = self.api.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(self.api.get("/cases").status_code, 401)

    def test_bounded_case_and_timeline_pages(self):
        headers = self.headers()
        ids = [self.api.post("/cases", headers=headers, json={"title": f"Case {n}"}).json()["case_id"]
               for n in range(3)]
        full = self.api.get("/cases", headers=headers).json()
        first = self.api.get("/cases?limit=2", headers=headers).json()
        second = self.api.get("/cases?limit=2&offset=2", headers=headers).json()
        self.assertEqual(first + second, full)
        self.assertEqual({row["case_id"] for row in full}, set(ids))
        path = f"/cases/{ids[0]}"
        self.assertEqual(self.api.post(path+"/notes", headers=headers, json={"note":"Synthetic review"}).status_code, 201)
        timeline = path+"/timeline"
        self.assertEqual(self.api.get(timeline+"?limit=1", headers=headers).json() +
                         self.api.get(timeline+"?limit=1&offset=1", headers=headers).json(),
                         self.api.get(timeline, headers=headers).json())
        for url in ("/cases?limit=101", "/cases?offset=-1", timeline+"?limit=201",
                    timeline+"?offset=10001"):
            self.assertEqual(self.api.get(url, headers=headers).status_code, 422)
        self.assertEqual(self.api.get("/cases?offset=1").status_code, 401)
        self.assertEqual(self.api.get("/cases?offset=1", headers=self.headers(sub="unknown")).status_code, 403)

    def test_hosted_factory_refuses_sqlite(self):
        from enterprise_core.api import create_hosted_app
        with self.assertRaisesRegex(RuntimeError, "requires PostgreSQL"):
            with TestClient(create_hosted_app()):
                pass

    def test_signed_token_scope_and_role(self):
        for kwargs in [dict(aud="web-client"), dict(org_id="org_other"), dict(exp=1),
                       dict(iss="https://other.example/")]:
            with self.subTest(kwargs=kwargs):
                self.assertEqual(self.api.post("/cases", headers=self.headers(**kwargs),
                                               json={"title":"x"}).status_code, 401)
        for sub in ["bob", "unknown"]:
            self.assertEqual(self.api.post("/cases", headers=self.headers(sub=sub),
                                           json={"title":"x"}).status_code, 403)

    def test_preserve_retry_and_download_after_restart(self):
        headers = self.headers()
        case_id = self.api.post("/cases", headers=headers, json={"title":"Review"}).json()["case_id"]
        path = f"/cases/{case_id}/evidence"
        raw = export_audit_json(create_audit_report({}, 0, False, 0.2, "low", "review", [])).encode()
        result = self.api.post(path, headers=headers, content=raw)
        self.assertEqual(result.status_code, 200, result.text)
        receipt = result.json()
        self.assertEqual(self.api.post(path, headers=headers, content=raw).json(), receipt)
        self.assertEqual(self.api.post(path, headers=headers, content=b"{}").status_code,422)
        self.assertEqual(self.api.post(path, headers=headers, content=b"x"*1048577).status_code,413)
        with TestClient(create_app()) as restarted:
            url = path + "/" + receipt["sha256"]
            self.assertEqual(restarted.get(url, headers=headers).content,raw)
            self.assertEqual(restarted.get(url, headers=self.headers(sub="bob")).status_code,403)

    def test_partial_assessment_bounds_and_abstention(self):
        body = dict(amount="1200", currency="USD", country_mismatch=True, unusual_activity=False)
        def preview():
            return self.api.post("/assessments", headers=self.headers(), json=body).json()
        result = preview()
        self.assertEqual(result["possible_rule_scores"], {"minimum":55, "maximum":75})
        self.assertIsNone(result["rule_score"])
        body["new_account"] = False
        self.assertEqual(preview()["possible_rule_scores"], {"minimum":55, "maximum":55})
        body["currency"] = "EUR"
        self.assertIsNone(preview()["possible_rule_scores"])

    def test_abstention_and_reason_codes(self):
        body = dict(amount="1200", currency="USD")
        post = lambda: self.api.post("/assessments", headers=self.headers(), json=body)
        self.assertIsNone(post().json()["rule_score"])
        body.update(country_mismatch=True, new_account=True, unusual_activity=True)
        result = post().json()
        self.assertEqual((result["rule_score"],len(result["reason_codes"])),(100,4))
        body["currency"] = "IQD"
        self.assertEqual(post().json()["risk_band"], "abstain")
        body["new_account"] = "false"
        self.assertEqual(post().status_code,422)

    def test_intake_retry_and_conflict_preserve_original(self):
        headers = self.headers()
        case_id = self.api.post("/cases", headers=headers, json={"title":"Intake"}).json()["case_id"]
        path = f"/cases/{case_id}/transactions/{uuid4()}"
        body = {"amount":"19.00", "currency":"USD"}
        first = self.api.put(path, headers=headers, json=body)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(self.api.put(path,headers=headers,json=body).json(),first.json())
        self.assertEqual(self.api.put(path,headers=headers,json=body | {"amount":"20"}).status_code,409)
        self.assertEqual(self.api.put(path,headers=self.headers(sub="bob"),json=body).status_code,403)
        digest = first.json()["receipt"]["sha256"]
        result = self.api.get(f"/cases/{case_id}/evidence/{digest}",headers=headers)
        self.assertEqual(result.json()["transaction"]["amount"], "19.00")

    def test_service_savepoint_conflict_and_outer_rollback(self):
        from sqlalchemy import select, func
        from enterprise_core import evidence
        from enterprise_core.authentication import VerifiedPrincipal
        from enterprise_core.models import CaseEvidence, TransactionReceipt, AuditEvent

        case_id = self.api.post("/cases", headers=self.headers(),
                                json={"title": "Savepoint regression"}).json()["case_id"]
        principal = VerifiedPrincipal("alice", self.issuer, "case-api")
        original = export_audit_json(create_audit_report({}, 0, False, 0, "low", "review", [])).encode()
        changed = export_audit_json(create_audit_report({}, 1, False, 0, "low", "review", [])).encode()
        request_id = str(uuid4())
        engine = make_engine()
        try:
            with Session(engine) as session:
                evidence.record_transaction(session, principal, self.tenant, case_id, request_id, original)
                session.rollback()
            with Session(engine) as session, session.begin():
                self.assertEqual(session.scalar(select(func.count()).select_from(CaseEvidence)), 0)
                self.assertEqual(session.scalar(select(func.count()).select_from(TransactionReceipt)), 0)
                receipt = evidence.record_transaction(session, principal, self.tenant, case_id, request_id, original)
            with Session(engine) as session, session.begin():
                with self.assertRaises(evidence.RequestConflict):
                    evidence.record_transaction(session, principal, self.tenant, case_id, request_id, changed)
                self.assertEqual(evidence.record_transaction(session, principal, self.tenant, case_id, request_id, original), receipt)
            with Session(engine) as session:
                self.assertEqual(session.scalar(select(func.count()).select_from(CaseEvidence)), 1)
                self.assertEqual(session.scalar(select(func.count()).select_from(TransactionReceipt)), 1)
                self.assertEqual(session.scalar(select(func.count()).select_from(AuditEvent).where(
                    AuditEvent.event_type == "evidence.preserved")), 1)
        finally:
            engine.dispose()

    def test_persisted_receipt_retries_are_read_only(self):
        from enterprise_core import evidence
        from enterprise_core.authentication import VerifiedPrincipal
        from enterprise_core.authorization import AuthorizationDenied

        case_id = self.api.post("/cases", headers=self.headers(),
                                json={"title": "Immutable retry"}).json()["case_id"]
        principal = VerifiedPrincipal("alice", self.issuer, "case-api")
        original = export_audit_json(create_audit_report({}, 0, False, 0, "low", "review", [])).encode()
        changed = export_audit_json(create_audit_report({}, 1, False, 0, "low", "review", [])).encode()
        request_id = str(uuid4())
        engine = make_engine()
        try:
            with Session(engine) as session, session.begin():
                receipt = evidence.record_transaction(session, principal, self.tenant, case_id, request_id, original)
            with Session(engine) as session, session.begin():
                with patch.object(session, "begin_nested", side_effect=AssertionError("Unexpected savepoint")), patch.object(
                    evidence, "_preserve_validated", side_effect=AssertionError("Unexpected evidence write")):
                    self.assertEqual(evidence.record_transaction(session, principal, self.tenant, case_id,
                                                                  request_id, original), receipt)
                    with self.assertRaises(evidence.RequestConflict):
                        evidence.record_transaction(session, principal, self.tenant, case_id, request_id, changed)
                    with self.assertRaises(ValueError):
                        evidence.record_transaction(session, principal, self.tenant, case_id, request_id, b"{}")
                    with self.assertRaises(AuthorizationDenied):
                        evidence.record_transaction(session, VerifiedPrincipal("bob", self.issuer, "case-api"),
                                                    self.tenant, case_id, request_id, original)
        finally:
            engine.dispose()

    def test_transaction_case_lookup_and_receipt_query_share_tenant_scope(self):
        from sqlalchemy import event
        from enterprise_core import evidence
        from enterprise_core.authentication import VerifiedPrincipal

        case_id = self.api.post("/cases", headers=self.headers(),
                                json={"title": "Scoped lookup"}).json()["case_id"]
        principal = VerifiedPrincipal("alice", self.issuer, "case-api")
        raw = export_audit_json(create_audit_report({}, 0, False, 0, "low", "review", [])).encode()
        request_id = str(uuid4())
        engine = make_engine()
        statements = []
        def capture(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement.lower())
        try:
            with Session(engine) as session, session.begin():
                expected = evidence.record_transaction(session, principal, self.tenant, case_id, request_id, raw)
            event.listen(engine, "before_cursor_execute", capture)
            with Session(engine) as session, session.begin():
                self.assertEqual(evidence.record_transaction(session, principal, self.tenant, case_id,
                                                              request_id, raw), expected)
            reads = [s for s in statements if s.lstrip().startswith("select")]
            self.assertEqual(len(reads), 2, reads)
            self.assertIn("left outer join transaction_receipts", reads[1])
            self.assertIn("left outer join case_evidence", reads[1])
            with Session(engine) as session, session.begin():
                with self.assertRaises(LookupError):
                    evidence.record_transaction(session, principal, self.tenant, str(uuid4()), request_id, raw)
        finally:
            engine.dispose()

    def test_case_assignment_note_and_transition(self):
        headers = self.headers()
        case_id = self.api.post("/cases",headers=headers,json={"title":"Case A"}).json()["case_id"]
        path = f"/cases/{case_id}"
        self.assertEqual(self.api.put(path+"/assignment",headers=headers,json={"subject":"bob"}).status_code,404)
        self.assertEqual(self.api.put(path+"/assignment",headers=headers,json={"subject":"alice"}).status_code,200)
        self.assertEqual(self.api.post(path+"/notes",headers=headers,json={"note":"Reviewed receipt"}).status_code,201)
        self.assertEqual(self.api.put(path+"/status",headers=headers,json={"status":"in_review"}).status_code,200)
        timeline = self.api.get(path+"/timeline",headers=headers).json()
        self.assertEqual([e["event"] for e in timeline],["case.created","case.assigned","case.note","case.status_changed"])

    def test_policy_matrix_216_synthetic_inputs(self):
        from itertools import product
        from enterprise_core.api import TransactionInput, assess
        for amount, currency, flags in product(["0","999.99","1000","1000.01"],
                                               ["USD","IQD"], product([None,False,True],repeat=3)):
            result = assess(TransactionInput(amount=amount,currency=currency,
                country_mismatch=flags[0],new_account=flags[1],unusual_activity=flags[2]))
            if currency == "IQD" or None in flags:
                self.assertEqual((result["risk_band"],result["rule_score"]),("abstain",None))
            else:
                expected = (25 if amount=="1000.01" else 0) + sum(
                    weight for flag, weight in zip(flags,[30,20,25]) if flag)
                self.assertEqual(result["rule_score"],expected)

    def test_forge_verification_requires_trusted_installation_and_fresh_membership(self):
        from types import SimpleNamespace
        from enterprise_core.models import CaseEvidence
        self.enterContext(patch.dict(os.environ, {
            "FRAUDSHIELD_FORGE_APP_ID":"test-app",
            "FRAUDSHIELD_FORGE_INSTALLATION_ID":"installation",
            "FRAUDSHIELD_FORGE_ENVIRONMENT_ID":"env",
            "FRAUDSHIELD_FORGE_ACCOUNT_BINDINGS":json.dumps({"account":"alice","viewer":"bob"}),
        }))
        keys = self.enterContext(patch("enterprise_core.forge_remote.forge_keys"))
        keys.return_value.get_signing_key_from_jwt.return_value = SimpleNamespace(key=self.key.public_key())
        now = int(time.time())
        app = {"id":"test-app","installationId":"installation","environment":{"id":"env"},
               "module":{"key":"fraudshield-case-receipt"}}
        claims = {"iss":"forge/invocation-token","aud":"test-app","iat":now,"nbf":now,"exp":now+60,
                  "principal":"account","app":app}

        def invocation(**changes):
            token = jwt.encode(claims | changes,self.key,algorithm="RS256",headers={"kid":"test"})
            return {"Authorization":"Bearer " + token}

        headers = self.headers()
        case = self.api.post("/cases",headers=headers,json={"title":"Forge"}).json()["case_id"]
        receipt = self.api.put(f"/cases/{case}/transactions/{uuid4()}",headers=headers,
                               json={"amount":"5","currency":"USD"}).json()["receipt"]
        path = f"/forge/cases/{case}/receipts"
        url = path + "/" + receipt["sha256"] + "/verify"
        self.assertEqual(self.api.get(path,headers=invocation()).json(),{"receipts":[receipt]})
        verified = self.api.post(url,headers=invocation())
        self.assertEqual(verified.status_code,200,verified.text)
        self.assertEqual(set(verified.json()),{"case_id","sha256","verified","checked_at"})
        self.assertTrue(verified.json()["verified"])
        timeline = self.api.get(f"/cases/{case}/timeline",headers=headers).json()
        self.assertEqual(timeline[-1]["event"],"evidence.verified")
        for changes, status in [
            ({"aud":"other"},401),({"exp":1},401),({"principal":"viewer"},403),
            ({"principal":"other"},403),({"actorAccountId":"impersonator"},403),
            ({"app":app | {"installationId":"other"}},403),
            ({"app":app | {"environment":{"id":"other"}}},403),
            ({"app":app | {"id":"other"}},403)]:
            with self.subTest(changes=changes):
                self.assertEqual(self.api.post(url,headers=invocation(**changes)).status_code,status)
        report_url = url.removesuffix("verify") + "report-verify"
        report_app = app | {"installationId": "confluence-install",
                            "module": {"key": "fraudshield-evidence-report"}}
        with patch.dict(os.environ, {"FRAUDSHIELD_CONFLUENCE_INSTALLATION_ID": "confluence-install"}):
            report_headers = invocation(app=report_app)
            self.assertEqual(self.api.post(report_url, headers=report_headers).status_code, 200)
            for malformed in ("invalid", "A"*64, "0"*63, "0"*65):
                with self.subTest(digest=malformed):
                    bad = path + "/" + malformed
                    self.assertEqual(self.api.post(bad+"/verify", headers=invocation()).status_code, 422)
                    self.assertEqual(self.api.post(bad+"/report-verify", headers=report_headers).status_code, 422)
            self.assertEqual(self.api.post(path+"/"+"0"*64+"/verify", headers=invocation()).status_code, 404)
            self.assertEqual(self.api.post(path+"/"+"0"*64+"/report-verify", headers=report_headers).status_code, 404)
            self.assertEqual(self.api.post(report_url, headers=invocation()).status_code, 403)
            self.assertEqual(self.api.post(url, headers=report_headers).status_code, 403)
            self.assertEqual(self.api.post("/forge/cases/pilot", headers=report_headers).status_code, 403)
            self.assertEqual(self.api.get(path, headers=report_headers).status_code, 403)
            self.assertEqual(self.api.post(report_url, headers=invocation(app=report_app, principal="viewer")).status_code, 403)
        # A valid invocation must stop working immediately after membership revocation.
        from sqlalchemy import select
        engine = make_engine()
        try:
            with Session(engine) as session, session.begin():
                membership = session.scalar(select(TenantMembership).where(
                    TenantMembership.tenant_id == self.tenant,
                    TenantMembership.subject_id == "alice"))
                membership.active = False
            self.assertEqual(self.api.get(path, headers=invocation()).status_code, 403)
            self.assertEqual(self.api.post(url, headers=invocation()).status_code, 403)
            self.assertEqual(self.api.post("/forge/cases/pilot", headers=invocation()).status_code, 403)
            with patch.dict(os.environ, {"FRAUDSHIELD_CONFLUENCE_INSTALLATION_ID": "confluence-install"}):
                self.assertEqual(self.api.post(report_url, headers=invocation(app=report_app)).status_code, 403)
            with Session(engine) as session, session.begin():
                membership = session.scalar(select(TenantMembership).where(
                    TenantMembership.tenant_id == self.tenant,
                    TenantMembership.subject_id == "alice"))
                membership.active = True
            self.corrupt_fixture(engine, case, receipt["sha256"], b"synthetic corruption")
            self.assertEqual(self.api.post(url,headers=invocation()).status_code,409)
        finally:
            engine.dispose()

    def test_forge_distinct_investigators_and_unmapped_signed_actor(self):
        from types import SimpleNamespace
        from sqlalchemy import select
        from enterprise_core.models import AuditEvent, CaseEvidence
        engine = make_engine()
        try:
            with Session(engine) as session, session.begin():
                session.add(TenantMembership(tenant_id=self.tenant, subject_id="carol",
                                             role="investigator"))
            bindings = {"account-a":"alice", "account-c":"carol", "account-b":"bob"}
            self.enterContext(patch.dict(os.environ, {
                "FRAUDSHIELD_FORGE_APP_ID":"test-app",
                "FRAUDSHIELD_FORGE_INSTALLATION_ID":"installation",
                "FRAUDSHIELD_FORGE_ENVIRONMENT_ID":"env",
                "FRAUDSHIELD_FORGE_ACCOUNT_BINDINGS":json.dumps(bindings),
                "FRAUDSHIELD_PILOT_TENANT_ID":self.tenant,
                "FRAUDSHIELD_CONFLUENCE_INSTALLATION_ID":"confluence-install",
            }))
            keys = self.enterContext(patch("enterprise_core.forge_remote.forge_keys"))
            keys.return_value.get_signing_key_from_jwt.return_value = SimpleNamespace(key=self.key.public_key())

            def invocation(account, report=False, **changes):
                now = int(time.time())
                claims = {"iss":"forge/invocation-token","aud":"test-app","iat":now,
                          "nbf":now,"exp":now+60,"principal":account,
                          "app":{"id":"test-app","installationId":"confluence-install" if report else "installation",
                                 "environment":{"id":"env"},"module":{"key":"fraudshield-evidence-report" if report else "fraudshield-case-receipt"}}}
                return {"Authorization":"Bearer "+jwt.encode(claims | changes,self.key,algorithm="RS256",headers={"kid":"test"})}

            result = self.api.post("/forge/cases/pilot",headers=invocation("account-a"))
            self.assertEqual(result.status_code,200,result.text)
            receipt = result.json()
            case = receipt["case_id"]
            path = f"/forge/cases/{case}/receipts/{receipt['sha256']}"
            self.assertEqual(self.api.post(path+"/verify",headers=invocation("account-a")).status_code,200)
            self.assertEqual(self.api.post(path+"/verify",headers=invocation("account-c")).status_code,200)
            self.assertEqual(self.api.post(path+"/report-verify",headers=invocation("account-c",True)).status_code,200)
            for account in ("unmapped","account-b"):
                for report in (False,True):
                    with self.subTest(account=account,report=report):
                        endpoint=path+("/report-verify" if report else "/verify")
                        self.assertEqual(self.api.post(endpoint,headers=invocation(account,report)).status_code,403)
            # Signed token alone does not excuse a malformed mapping configuration.
            for raw in ('{"account-a":"alice","alias":"alice"}',
                        '{"account-a":"alice","account-a":"carol"}',
                        '{"account-a":"alice","bad":null}', '{}', '[]',
                        '{"account-a":"alice","bad":" bob"}'):
                with self.subTest(mapping=raw), patch.dict(os.environ,{"FRAUDSHIELD_FORGE_ACCOUNT_BINDINGS":raw}):
                    self.assertEqual(self.api.post(path+"/verify",headers=invocation("account-a")).status_code,503)
            with Session(engine) as session:
                events=session.scalars(select(AuditEvent).where(AuditEvent.event_type=="evidence.verified",
                    AuditEvent.object_id==case)).all()
                self.assertEqual(sorted(e.actor_id for e in events),["alice","carol","carol"])
                original=session.scalar(select(CaseEvidence).where(CaseEvidence.case_id==case))
                import hashlib
                self.assertEqual(hashlib.sha256(original.payload).hexdigest(),receipt["sha256"])
        finally:
            engine.dispose()

    def test_forge_preinstall_rejects_unauthenticated_requests_without_key_lookup(self):
        # The first deployment's read-only preflight occurs before installation IDs exist.
        case = "00000000-0000-4000-8000-000000000001"
        route = f"/forge/cases/{case}/receipts"
        digest = "0" * 64
        endpoints = [("GET", route), ("POST", "/forge/cases/pilot"),
                     ("POST", route + "/" + digest + "/verify"),
                     ("POST", route + "/" + digest + "/report-verify")]
        settings = {"FRAUDSHIELD_FORGE_APP_ID": "",
                    "FRAUDSHIELD_FORGE_INSTALLATION_ID": "",
                    "FRAUDSHIELD_CONFLUENCE_INSTALLATION_ID": "",
                    "FRAUDSHIELD_FORGE_ENVIRONMENT_ID": ""}
        with patch.dict(os.environ, settings), patch("enterprise_core.forge_remote.forge_keys") as keys:
            for method, url in endpoints:
                for headers in ({}, {"Authorization": "Basic invalid"}, {"Authorization": "Bearer"}):
                    with self.subTest(method=method, url=url, headers=headers):
                        response = self.api.request(method, url, headers=headers)
                        self.assertEqual(response.status_code, 401, response.text)
                response = self.api.request(method, url, headers={"Authorization": "Bearer synthetic"})
                self.assertEqual(response.status_code, 503, response.text)
            keys.assert_not_called()

    def test_pilot_is_tenant_gated_repeatable_and_verifiable(self):
        from enterprise_core.forge_remote import forge_identity
        from enterprise_core.authentication import VerifiedPrincipal
        app = self.api.app
        principal = VerifiedPrincipal("alice", "test", "test")
        app.dependency_overrides[forge_identity] = lambda: principal
        path = "/forge/cases/pilot"
        with patch.dict(os.environ, {"FRAUDSHIELD_PILOT_TENANT_ID":str(uuid4())}):
            self.assertEqual(self.api.post(path).status_code,403)
        with patch.dict(os.environ, {"FRAUDSHIELD_PILOT_TENANT_ID":self.tenant}):
            principal = VerifiedPrincipal("bob", "test", "test")
            self.assertEqual(self.api.post(path).status_code,403)
            self.assertEqual(self.api.get("/cases",headers=self.headers()).json(),[])
            principal = VerifiedPrincipal("alice", "test", "test")
            response = self.api.post(path)
            self.assertEqual(response.status_code,200,response.text)
            receipt = response.json()
            self.assertEqual(self.api.post(path).json(),receipt)
            case = receipt["case_id"]
            url = f"/forge/cases/{case}/receipts/{receipt['sha256']}/verify"
            self.assertTrue(self.api.post(url).json()["verified"])
            events = self.api.get(f"/cases/{case}/timeline",headers=self.headers()).json()
            self.assertEqual([e["event"] for e in events],
                             ["case.created","evidence.preserved","evidence.verified"])

    def test_download_fails_closed_on_corrupt_original(self):
        from enterprise_core.models import CaseEvidence
        headers = self.headers()
        case = self.api.post("/cases", headers=headers, json={"title":"Integrity regression"}).json()["case_id"]
        raw = export_audit_json(create_audit_report({}, 0, False, 0.2, "low", "review", [])).encode()
        path = f"/cases/{case}/evidence"
        receipt = self.api.post(path, headers=headers, content=raw).json()
        digest = receipt["sha256"]
        self.assertEqual(self.api.get(path+"/invalid", headers=headers).status_code,422)
        self.assertEqual(self.api.get(path+"/"+"0"*64, headers=headers).status_code,404)
        self.assertEqual(self.api.get(path+"/"+digest, headers=headers).content,raw)
        engine = make_engine()
        try:
            self.corrupt_fixture(engine, case, digest, b"synthetic corruption")
            result = self.api.get(path+"/"+digest, headers=headers)
            self.assertEqual(result.status_code,409)
            self.assertNotIn(b"synthetic corruption",result.content)
            self.assertEqual(self.api.post(path, headers=headers, content=raw).status_code,409)
            with Session(engine) as session:
                self.assertEqual(session.get(CaseEvidence,(self.tenant,case,digest)).payload,b"synthetic corruption")
            self.assertEqual(self.api.get(path+"/"+digest,headers=self.headers(sub="bob")).status_code,403)
            timeline = self.api.get(f"/cases/{case}/timeline",headers=headers).json()
            self.assertEqual([e["event"] for e in timeline],
                             ["case.created","evidence.preserved","evidence.exported"])
        finally:
            engine.dispose()

    def test_transaction_boundary_and_invalid_inputs_are_not_preserved(self):
        headers = self.headers()
        case = self.api.post("/cases",headers=headers,json={"title":"Input validation"}).json()["case_id"]
        path = f"/cases/{case}/transactions/{uuid4()}"
        valid = {"amount":"1000.00","currency":"USD","country_mismatch":False,
                 "new_account":False,"unusual_activity":False}
        for changes in ({"amount":1000}, {"amount":True}, {"amount":"1e3"},
                        {"amount":"-1"}, {"amount":"01"}, {"amount":"1.001"},
                        {"amount":"1000000000"}, {"currency":"usd"},
                        {"country_mismatch":1}, {"new_account":"false"},
                        {"unusual_activity":[]}, {"tenant_id":str(uuid4())}):
            with self.subTest(changes=changes):
                self.assertEqual(self.api.put(path,headers=headers,json=valid | changes).status_code,422)
        events = self.api.get(f"/cases/{case}/timeline",headers=headers).json()
        self.assertEqual([e["event"] for e in events],["case.created"])
        first = self.api.put(path,headers=headers,json=valid)
        self.assertEqual(first.status_code,200,first.text)
        self.assertEqual(first.json()["assessment"]["rule_score"],0)
        self.assertEqual(self.api.put(path,headers=headers,json=valid).json(),first.json())
        second = self.api.put(f"/cases/{case}/transactions/{uuid4()}",headers=headers,
                              json=valid | {"amount":"1000.01"})
        self.assertEqual(second.status_code,200,second.text)
        self.assertEqual(second.json()["assessment"]["rule_score"],25)
        abstain = self.api.post("/assessments",headers=headers,
                                json=valid | {"currency":"IQD","new_account":None}).json()
        self.assertIsNone(abstain["rule_score"])
        self.assertEqual(set(abstain["reason_codes"]),{"unsupported_currency","missing_indicators"})
        for suffix, body in (("/status",{"status":"closed","tenant_id":str(uuid4())}),
                             ("/assignment",{"subject":"alice","role":"tenant_admin"})):
            self.assertEqual(self.api.put(f"/cases/{case}"+suffix,headers=headers,json=body).status_code,422)

    def test_validation_errors_do_not_reflect_sensitive_inputs(self):
        marker = "synthetic-private-marker"
        response = self.api.post("/cases", headers=self.headers(),
                                 json={"title": "Test", marker: marker})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(marker, response.text)
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        self.assertEqual(response.json(), {"detail": "Invalid request. Check the API schema."})

    def test_declared_request_limit(self):
        for length, status in (("1048577", 413), ("invalid", 400), ("-1", 400)):
            with self.subTest(length=length):
                response = self.api.post("/cases", headers={
                    **self.headers(), "Content-Length": length}, json={"title": "Test"})
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.headers.get("cache-control"), "no-store")

    def test_sensitive_responses_are_not_cacheable(self):
        headers = self.headers()
        for response in (
            self.api.get("/cases", headers=headers),
            self.api.get("/cases"),
            self.api.post("/cases", headers=self.headers(sub="bob"), json={"title":"Denied"}),
            self.api.post("/cases", headers=headers, json={"title":""}),
        ):
            with self.subTest(status=response.status_code):
                self.assertEqual(response.headers.get("cache-control"), "no-store")
                self.assertEqual(response.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(self.api.get("/cases", headers=headers).status_code, 200)
        self.assertEqual(self.api.get("/cases").status_code, 401)

    def test_revoked_membership_denies_existing_token_on_all_case_routes(self):
        from sqlalchemy import select
        headers = self.headers()
        case = self.api.post("/cases", headers=headers, json={"title":"Revocation"}).json()["case_id"]
        path = f"/cases/{case}"
        body = {"amount":"10.00","currency":"USD"}
        receipt = self.api.put(path+"/transactions/"+str(uuid4()), headers=headers, json=body).json()["receipt"]
        evidence_url = path+"/evidence/"+receipt["sha256"]
        self.assertEqual(self.api.get(evidence_url, headers=headers).status_code, 200)
        engine = make_engine()
        try:
            with Session(engine) as session, session.begin():
                membership = session.scalar(select(TenantMembership).where(
                    TenantMembership.tenant_id == self.tenant,
                    TenantMembership.subject_id == "alice"))
                membership.active = False
            for method, url, kwargs in (
                ("GET", "/cases", {}),
                ("GET", path+"/timeline", {}),
                ("GET", evidence_url, {}),
                ("POST", "/cases", {"json":{"title":"Forbidden"}}),
                ("POST", path+"/notes", {"json":{"note":"Forbidden"}}),
                ("PUT", path+"/status", {"json":{"status":"in_review"}}),
                ("PUT", path+"/assignment", {"json":{"subject":"alice"}}),
                ("PUT", path+"/transactions/"+str(uuid4()), {"json":body}),
                ("POST", "/assessments", {"json":body}),
            ):
                with self.subTest(method=method, url=url):
                    self.assertEqual(self.api.request(method,url,headers=headers,**kwargs).status_code,403)
            with Session(engine) as session, session.begin():
                membership = session.scalar(select(TenantMembership).where(
                    TenantMembership.tenant_id == self.tenant,
                    TenantMembership.subject_id == "alice"))
                membership.active = True
            events = self.api.get(path+"/timeline",headers=headers).json()
            self.assertEqual([e["event"] for e in events],
                             ["case.created","evidence.preserved","evidence.exported"])
            self.assertEqual(len(self.api.get("/cases",headers=headers).json()),1)
        finally:
            engine.dispose()

    def test_foreign_tenant_case_and_receipt_are_inaccessible(self):
        from enterprise_core import cases, evidence
        from enterprise_core.authentication import VerifiedPrincipal
        from enterprise_core.forge_remote import forge_identity
        from enterprise_core.models import CaseEvidence
        foreign = str(uuid4())
        engine = make_engine()
        raw = export_audit_json(create_audit_report({}, 0, False, 0.2, "low", "review", [])).encode()
        try:
            with Session(engine) as session, session.begin():
                session.add(TenantMembership(tenant_id=foreign, subject_id="foreign-user", role="investigator"))
                session.flush()
                row = cases.create_case(session, tenant_id=foreign, actor_id="foreign-user", title="Foreign secret")
                case_id = row.id
                receipt = evidence.preserve(session, VerifiedPrincipal("foreign-user", self.issuer, "case-api"),
                                            foreign, case_id, raw)
                digest = receipt["sha256"]
            headers = self.headers()
            path = f"/cases/{case_id}"
            self.assertEqual(self.api.get("/cases", headers=headers).json(), [])
            self.assertEqual(self.api.get(path+"/timeline", headers=headers).json(), [])
            for method, url, kwargs in (
                ("GET", path+"/evidence/"+digest, {}),
                ("POST", path+"/evidence", {"content":raw}),
                ("POST", path+"/notes", {"json":{"note":"Forbidden"}}),
                ("PUT", path+"/status", {"json":{"status":"closed"}}),
                ("PUT", path+"/assignment", {"json":{"subject":"alice"}}),
                ("PUT", path+"/transactions/"+str(uuid4()), {"json":{"amount":"5","currency":"USD"}}),
            ):
                with self.subTest(method=method, url=url):
                    self.assertEqual(self.api.request(method, url, headers=headers, **kwargs).status_code, 404)
            self.api.app.dependency_overrides[forge_identity] = lambda: VerifiedPrincipal("alice", self.issuer, "case-api")
            try:
                forge_path = f"/forge/cases/{case_id}/receipts"
                self.assertEqual(self.api.get(forge_path).json(), {"receipts":[]})
                self.assertEqual(self.api.post(forge_path+"/"+digest+"/verify").status_code, 404)
            finally:
                self.api.app.dependency_overrides.pop(forge_identity, None)
            with Session(engine) as session:
                original = cases.get_case(session, tenant_id=foreign, case_id=case_id)
                self.assertEqual(original.status, "open")
                self.assertIsNone(original.assigned_subject)
                self.assertEqual(session.get(CaseEvidence,(foreign,case_id,digest)).payload,raw)
                events = cases.list_case_events(session, tenant_id=foreign, case_id=case_id)
                self.assertEqual([e.event_type for e in events], ["case.created","evidence.preserved"])
        finally:
            engine.dispose()

    def test_intake_retry_rejects_corrupt_original_without_repair(self):
        from enterprise_core.models import CaseEvidence
        headers = self.headers()
        case = self.api.post("/cases",headers=headers,json={"title":"Retry integrity"}).json()["case_id"]
        path = f"/cases/{case}/transactions/{uuid4()}"
        body = {"amount":"5","currency":"USD"}
        first = self.api.put(path,headers=headers,json=body)
        self.assertEqual(first.status_code,200)
        digest = first.json()["receipt"]["sha256"]
        engine = make_engine()
        try:
            self.corrupt_fixture(engine, case, digest, b"corrupt")
            self.assertEqual(self.api.put(path,headers=headers,json=body).status_code,409)
            with Session(engine) as session:
                self.assertEqual(session.get(CaseEvidence,(self.tenant,case,digest)).payload,b"corrupt")
            events = self.api.get(f"/cases/{case}/timeline",headers=headers).json()
            self.assertEqual([event["event"] for event in events],["case.created","evidence.preserved"])
        finally:
            engine.dispose()
