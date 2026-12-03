"""Tenant-scoped durable case and evidence workbench."""
import json
from pathlib import Path

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from enterprise_core import evidence, secure_cases
from enterprise_core.authorization import AuthorizationDenied
from enterprise_core.database import make_engine, make_session_factory
from enterprise_core.streamlit_auth import require_page_enterprise_access

st.set_page_config(page_title="Enterprise cases", layout="wide")
access = require_page_enterprise_access(st)
if access is None:
    st.info("Sign in to an enterprise deployment to open persistent cases.")
    st.stop()

st.title("Enterprise cases")
principal = access.principal
tenant = access.tenant.tenant_id
engine = make_engine()
sessions = make_session_factory(engine)
scope = {"principal": principal, "tenant_id": tenant}
try:
    if access.tenant.role in {"analyst", "investigator", "tenant_admin"}:
        with st.form("create_case", clear_on_submit=True):
            title = st.text_input("Case title", max_chars=160)
            if st.form_submit_button("Create case"):
                with sessions.begin() as session:
                    secure_cases.create_case(session, **scope, title=title)
    case_page = int(st.number_input("Case page", min_value=1, max_value=201, value=1,
                                    step=1, key=f"case-page-{tenant}-{principal.subject_id}"))
    with sessions.begin() as session:
        rows = secure_cases.list_cases(session, **scope, limit=50, offset=(case_page-1)*50)
        labels = {row.id: row.title for row in rows}
    st.caption(f"Case page {case_page} · {len(labels)} results · newest cases first")
    if not labels:
        st.info("No cases on this page. Select an earlier page or create a case.")
        st.stop()
    case_id = st.selectbox("Case", list(labels), format_func=lambda key: f"{labels[key]} · {key}")
    can_handle = access.tenant.role in {"investigator", "tenant_admin"}
    if access.tenant.role in {"analyst", "investigator", "tenant_admin"}:
        with st.expander("Preview a transaction assessment"):
            from enterprise_core.api import TransactionInput, preview_assessment
            from pydantic import ValidationError
            with st.form("preview_assessment"):
                amount = st.text_input("Transaction amount", value="0.00")
                currency = st.text_input("Currency code", value="USD", max_chars=3)
                flags = {}
                for name, label in (("country_mismatch", "Country mismatch"),
                                    ("new_account", "New account"),
                                    ("unusual_activity", "Unusual activity")):
                    selected = st.selectbox(label, ["Unknown", "Yes", "No"])
                    flags[name] = {"Unknown": None, "Yes": True, "No": False}[selected]
                preview = st.form_submit_button("Preview rule score")
            if preview:
                try:
                    tx = TransactionInput(amount=amount, currency=currency.upper(), **flags)
                    assessment = preview_assessment(tx)
                    if assessment["rule_score"] is None:
                        st.warning("Manual review required · " + ", ".join(assessment["reason_codes"]).replace("_", " "))
                        bounds = assessment["possible_rule_scores"]
                        if bounds:
                            st.caption(f"Possible rule score with completed indicators: {bounds['minimum']}–{bounds['maximum']} of 100.")
                    else:
                        st.metric("Rule score", f"{assessment['rule_score']} / 100")
                        st.write("Risk band", assessment["risk_band"])
                        st.caption(", ".join(assessment["reason_codes"]) or "No indicators triggered.")
                except ValidationError:
                    st.error("Enter a non-negative amount with up to two decimal places and a three-letter currency code.")
            st.caption("Preview only. This calculation does not add transaction data to the case.")
    if can_handle:
        upload = st.file_uploader("Preserve an exported FraudShield audit (1 MiB maximum)", type=["json"], max_upload_size=1)
        if st.button("Preserve original", disabled=upload is None):
            with sessions.begin() as session:
                receipt = evidence.preserve(session, principal, tenant, case_id, upload.getvalue())
            st.session_state[f"latest-preserved-{tenant}-{principal.subject_id}-{case_id}"] = receipt["sha256"]
            st.success("Original preserved. Use this receipt in Jira or Confluence.")
            st.code(json.dumps(receipt), language="json")
    st.subheader("Custody timeline")
    event_page = int(st.number_input("Timeline page", min_value=1, max_value=51, value=1,
                                     step=1, key=f"timeline-page-{tenant}-{principal.subject_id}-{case_id}"))
    with sessions.begin() as session:
        events = secure_cases.list_case_events(session, **scope, case_id=case_id,
                                               limit=200, offset=(event_page-1)*200)
        st.dataframe([{"Time": e.occurred_at, "Event": e.event_type, "Actor": e.actor_id}
                      for e in events], hide_index=True)
    st.caption(f"Timeline page {event_page} · {len(events)} events · oldest events first")
    if not events:
        st.info("No events on this page. Select an earlier page.")
    if can_handle:
        recent = [json.loads(event.details_json)["sha256"] for event in events
                  if event.event_type == "evidence.preserved"]
        latest = st.session_state.get(f"latest-preserved-{tenant}-{principal.subject_id}-{case_id}")
        options = list(dict.fromkeys(([latest] if latest else []) + recent))
        selected = st.selectbox("Preserved evidence on this page", [*options, None],
                                key=f"receipt-{tenant}-{principal.subject_id}-{case_id}-{event_page}",
                                format_func=lambda item: item or "Enter another digest")
        st.caption("You may enter a known digest from any timeline page. Exports are checked against the current case and membership.")
        digest = selected or st.text_input("Evidence SHA-256", max_chars=64,
                                          key=f"digest-{tenant}-{principal.subject_id}-{case_id}")
        if selected:
            st.code(json.dumps({"schema": "fraudshield-receipt-v1", "case_id": case_id,
                                "sha256": selected}), language="json")
        if st.button("Prepare verified export", disabled=len(digest) != 64):
            with sessions.begin() as session:
                raw = evidence.retrieve(session, principal, tenant, case_id, digest)
            st.download_button("Download original bytes", raw, "audit.json", "application/octet-stream", on_click="ignore")
            receipt = {"schema": "fraudshield-receipt-v1", "case_id": case_id, "sha256": digest}
            st.code(json.dumps(receipt), language="json")
            verifier = Path(__file__).resolve().parents[1] / "tools" / "verify-export.html"
            st.download_button("Download offline verifier", verifier.read_bytes(), "verify-export.html",
                               "text/html", on_click="ignore")
            st.caption("Send the receipt through a separately trusted channel. The recipient can compare the exported file locally.")
except (AuthorizationDenied, LookupError):
    st.error("Case or evidence unavailable for this account.")
except ValueError as exc:
    st.error(str(exc))
except SQLAlchemyError:
    st.error("The case database is unavailable. Retry the operation.")
finally:
    engine.dispose()
