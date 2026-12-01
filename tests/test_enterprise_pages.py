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
