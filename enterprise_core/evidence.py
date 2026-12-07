"""Preserve exact uploaded audit bytes and record custody in the same transaction."""
import hashlib
import json

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from audit_verification import verify_uploaded_audit
from . import cases
from .models import AuditEvent, CaseEvidence, TransactionReceipt
from .secure_cases import require_context


class EvidenceIntegrityError(ValueError):
    """Stored original no longer agrees with its retained receipt."""


def custody(session, ctx, case_id, event, digest):
    session.add(AuditEvent(tenant_id=ctx.tenant_id, actor_id=ctx.subject_id,
                           event_type=event, object_type="case", object_id=case_id,
                           details_json=json.dumps({"sha256": digest})))
    session.flush()


def preserve(session, principal, tenant_id, case_id, raw):
    ctx = require_context(session, principal, tenant_id, "evidence.write")
    case = cases.get_case(session, tenant_id=ctx.tenant_id, case_id=case_id)
    if case is None:
        raise LookupError("Case unavailable.")
    if not verify_uploaded_audit(raw)[0]:
        raise ValueError("Audit integrity check failed.")
    digest = hashlib.sha256(raw).hexdigest()
    return _preserve_validated(session, ctx, case.id, raw, digest)


def _preserve_validated(session, ctx, case_id, raw, digest):
    """Persist bytes only after authorization and audit validation."""
    insert = {"postgresql": pg_insert, "sqlite": sqlite_insert}[session.get_bind().dialect.name]
    stmt = insert(CaseEvidence).values(tenant_id=ctx.tenant_id, case_id=case_id,
                                       actor_id=ctx.subject_id, payload=raw, digest=digest)
    inserted = session.scalar(stmt.on_conflict_do_nothing().returning(CaseEvidence.digest))
    if inserted:
        custody(session, ctx, case_id, "evidence.preserved", digest)
    else:
        stored = session.scalar(select(CaseEvidence.payload).where(
            CaseEvidence.tenant_id == ctx.tenant_id,
            CaseEvidence.case_id == case_id, CaseEvidence.digest == digest))
        if stored is None or stored != raw:
            raise EvidenceIntegrityError("Stored evidence integrity check failed.")
    return {"schema": "fraudshield-receipt-v1", "case_id": case_id, "sha256": digest}


def _checked_row(session, principal, tenant_id, case_id, digest):
    ctx = require_context(session, principal, tenant_id, "evidence.read")
    row = session.scalar(select(CaseEvidence).where(
        CaseEvidence.tenant_id == ctx.tenant_id, CaseEvidence.case_id == case_id,
        CaseEvidence.digest == digest))
    if row is None:
        raise LookupError("Evidence unavailable.")
    if hashlib.sha256(row.payload).hexdigest() != row.digest:
        raise EvidenceIntegrityError("Stored evidence integrity check failed.")
    return ctx, row


def check_original(session, principal, tenant_id, case_id, digest):
    ctx, _ = _checked_row(session, principal, tenant_id, case_id, digest)
    custody(session, ctx, case_id, "evidence.verified", digest)


def retrieve(session, principal, tenant_id, case_id, digest):
    ctx, row = _checked_row(session, principal, tenant_id, case_id, digest)
    custody(session, ctx, case_id, "evidence.exported", digest)
    return row.payload


class RequestConflict(ValueError):
    pass


def record_transaction(session, principal, tenant_id, case_id, request_id, raw):
    """Read immutable retries without writes; keep new evidence and receipts atomic."""
    ctx = require_context(session, principal, tenant_id, "evidence.write")
    case = cases.get_case(session, tenant_id=ctx.tenant_id, case_id=case_id)
    if case is None:
        raise LookupError("Case unavailable.")
    if not verify_uploaded_audit(raw)[0]:
        raise ValueError("Audit integrity check failed.")
    digest = hashlib.sha256(raw).hexdigest()
    key = {"tenant_id": ctx.tenant_id, "case_id": case.id, "request_id": request_id}
    # A persisted receipt is immutable. Join its retained original rather than
    # returning an unverified digest or writing a duplicate custody event.
    existing = session.execute(
        select(TransactionReceipt.digest, CaseEvidence.payload)
        .outerjoin(CaseEvidence, (CaseEvidence.tenant_id == TransactionReceipt.tenant_id)
                   & (CaseEvidence.case_id == TransactionReceipt.case_id)
                   & (CaseEvidence.digest == TransactionReceipt.digest))
        .where(TransactionReceipt.tenant_id == key["tenant_id"],
               TransactionReceipt.case_id == key["case_id"],
               TransactionReceipt.request_id == request_id)
    ).one_or_none()
    if existing is not None:
        stored_digest, payload = existing
        if payload is None or hashlib.sha256(payload).hexdigest() != stored_digest:
            raise EvidenceIntegrityError("Stored evidence integrity check failed.")
        if stored_digest != digest:
            raise RequestConflict("Transaction key conflict.")
        if payload != raw:
            raise EvidenceIntegrityError("Stored evidence integrity check failed.")
        return {"schema": "fraudshield-receipt-v1", "case_id": case.id, "sha256": digest}

    connection = session.connection()
    # SQLite legacy transaction mode requires a real outer transaction.
    if connection.dialect.name == "sqlite" and not connection.connection.driver_connection.in_transaction:
        connection.exec_driver_sql("BEGIN")
    # A concurrent insert may win after the initial read; retain the savepoint.
    with session.begin_nested():
        receipt = _preserve_validated(session, ctx, case.id, raw, digest)
        insert = {"postgresql": pg_insert, "sqlite": sqlite_insert}[session.get_bind().dialect.name]
        stmt = insert(TransactionReceipt).values(**key, digest=digest)
        inserted_digest = session.scalar(
            stmt.on_conflict_do_nothing().returning(TransactionReceipt.digest)
        )
        if inserted_digest is None:
            winner = session.get(TransactionReceipt, key)
            if winner is None or winner.digest != digest:
                raise RequestConflict("Transaction key conflict.")
        return receipt
