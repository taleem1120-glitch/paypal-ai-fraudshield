"""Exercise bounded case and timeline pages with a disposable SQLite store."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy.orm import Session
from enterprise_core.database import make_engine, initialize_schema
from enterprise_core.models import TenantMembership
from enterprise_core.cases import create_case
from enterprise_core.authentication import VerifiedPrincipal
from enterprise_core.authorization import TenantContext
from enterprise_core.streamlit_auth import EnterpriseSession


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "Streamlit runtime required")
class EnterprisePagesTests(unittest.TestCase):
    def test_case_pages_and_empty_timeline(self):
        from streamlit.testing.v1 import AppTest
        tenant = str(uuid4())
        with tempfile.TemporaryDirectory() as tmp:
            url = "sqlite:///" + str(Path(tmp) / "cases.db")
            engine = make_engine(url)
            try:
                initialize_schema(engine)
                with Session(engine) as session, session.begin():
                    session.add(TenantMembership(tenant_id=tenant, subject_id="viewer", role="viewer"))
                    for i in range(51):
                        create_case(session, tenant_id=tenant, actor_id="fixture", title=f"Case {i}")
                    create_case(session, tenant_id=str(uuid4()), actor_id="fixture", title="Foreign case")
                access = EnterpriseSession(VerifiedPrincipal("viewer", "https://fixture.invalid/", "fixture"),
                                           TenantContext(tenant, "viewer", "viewer"))
                page = Path(__file__).resolve().parents[1] / "pages/3_Enterprise_Cases.py"
                with patch.dict("os.environ", {"FRAUDSHIELD_DATABASE_URL":url}), patch(
                        "enterprise_core.streamlit_auth.require_page_enterprise_access", return_value=access):
                    app = AppTest.from_file(str(page), default_timeout=30).run()
                    self.assertFalse(app.exception)
                    self.assertEqual(len(app.selectbox[0].options), 50)
                    app.number_input[0].set_value(2).run()
                    self.assertFalse(app.exception)
                    self.assertEqual(len(app.selectbox[0].options), 1)
                    self.assertNotIn("Foreign case", app.selectbox[0].options[0])
                    app.number_input[1].set_value(2).run()
                    self.assertFalse(app.exception)
                    self.assertTrue(any("No events on this page" in x.value for x in app.info))
                    app.number_input[0].set_value(3).run()
                    self.assertFalse(app.exception)
                    self.assertTrue(any("No cases on this page" in x.value for x in app.info))
                    app.number_input[0].set_value(1).run()
                    self.assertFalse(app.exception)
                    self.assertEqual(len(app.selectbox[0].options), 50)
            finally:
                engine.dispose()

    def test_investigator_export_includes_offline_verifier_and_case_receipt(self):
        import json
        from streamlit.testing.v1 import AppTest
        from audit_reporting import create_audit_report, export_audit_json
        from enterprise_core.evidence import preserve

        tenant = str(uuid4())
        principal = VerifiedPrincipal("investigator", "https://fixture.invalid/", "fixture")
        access = EnterpriseSession(principal, TenantContext(tenant, "investigator", "investigator"))
        raw = export_audit_json(create_audit_report({}, 0, False, 0, "low", "review", [])).encode()
        with tempfile.TemporaryDirectory() as tmp:
            url = "sqlite:///" + str(Path(tmp) / "pilot.db")
            engine = make_engine(url)
            self.addCleanup(engine.dispose)
            initialize_schema(engine)
            with Session(engine) as session, session.begin():
                session.add(TenantMembership(tenant_id=tenant, subject_id="investigator", role="investigator"))
                case = create_case(session, tenant_id=tenant, actor_id="investigator", title="Pilot")
                receipt = preserve(session, principal, tenant, case.id, raw)
            root = Path(__file__).resolve().parents[1]
            with patch.dict("os.environ", {"FRAUDSHIELD_DATABASE_URL": url}), patch(
                    "enterprise_core.streamlit_auth.require_page_enterprise_access", return_value=access), patch(
                    "streamlit.download_button") as download:
                app = AppTest.from_file(str(root / "pages/3_Enterprise_Cases.py")).run()
                button = next(b for b in app.button if b.label == "Prepare verified export")
                button.click().run()
                self.assertFalse(app.exception)
                self.assertIn(receipt, [json.loads(block.value) for block in app.code])
                self.assertEqual(download.call_args_list[0].args[1], raw)
                self.assertEqual(download.call_args_list[1].args[1], (root / "tools/verify-export.html").read_bytes())
