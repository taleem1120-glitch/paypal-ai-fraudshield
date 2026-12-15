"""Tenant-bound read operations for authenticated Jira panels and Confluence reports."""
from datetime import datetime, timezone
from functools import lru_cache
import json
import os
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Response
import jwt
from sqlalchemy import select

from .authentication import VerifiedPrincipal
from .evidence import EvidenceIntegrityError, check_original
from .models import CaseEvidence
from .pilot_case import open_pilot_case
from .secure_cases import require_context


@lru_cache(maxsize=1)
def forge_keys():
    return jwt.PyJWKClient("https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json",
                           timeout=3, cache_keys=False)


def forge_identity(authorization: str = Header(default="")):
    return _verified_actor(authorization, "fraudshield-case-receipt", "FRAUDSHIELD_FORGE_INSTALLATION_ID")


def report_identity(authorization: str = Header(default="")):
    return _verified_actor(authorization, "fraudshield-evidence-report",
                           "FRAUDSHIELD_CONFLUENCE_INSTALLATION_ID")


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate account mapping key.")
        result[key] = value
    return result


def _account_bindings(raw):
    # One external account must identify exactly one distinct audit subject.
    # Reject the entire configuration if any entry is ambiguous or malformed.
    bindings = json.loads(raw, object_pairs_hook=_unique_json_object)
    if not isinstance(bindings, dict) or not bindings:
        raise ValueError("Invalid account mapping.")
    for account, subject in bindings.items():
        for value in (account, subject):
            if (not isinstance(value, str) or not value or len(value) > 128
                    or value.strip() != value or any(ord(c) < 32 or ord(c) == 127 for c in value)):
                raise ValueError("Invalid account mapping identity.")
    if len(set(bindings.values())) != len(bindings):
        raise ValueError("Account mapping must be one-to-one.")
    return bindings


def _verified_actor(authorization, module_key, installation_variable):
    # Reject anonymous or invalid authentication schemes even before installation
    # is provisioned. No protected operation can proceed until all IDs are set.
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token or len(token) > 16384:
        raise HTTPException(401, "Invalid invocation.")
    app_id = os.getenv("FRAUDSHIELD_FORGE_APP_ID")
    installation = os.getenv(installation_variable)
    environment = os.getenv("FRAUDSHIELD_FORGE_ENVIRONMENT_ID")
    if not all((app_id, installation, environment)):
        raise HTTPException(503, "Forge connection is not provisioned.")
    try:
        key = forge_keys().get_signing_key_from_jwt(token)
        claims = jwt.decode(token, key.key, algorithms=["RS256"], audience=app_id,
                            issuer="forge/invocation-token",
                            options={"require":["exp","iat","nbf","aud","iss"]})
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "Forge identity service unavailable.") from None
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid invocation.") from None
    app = claims.get("app")
    account = claims.get("principal")
    if (not isinstance(app, dict) or app.get("id") != app_id
            or app.get("installationId") != installation
            or not isinstance(app.get("environment"), dict)
            or app["environment"].get("id") != environment
            or not isinstance(app.get("module"), dict)
            or app["module"].get("key") != module_key
            or claims.get("actorAccountId") or not isinstance(account, str) or not account):
        raise HTTPException(403, "Untrusted installation or actor.")
    try:
        bindings = _account_bindings(os.environ["FRAUDSHIELD_FORGE_ACCOUNT_BINDINGS"])
    except (KeyError, ValueError):
        raise HTTPException(503, "Account mapping unavailable.") from None
    subject = bindings.get(account)
    if not isinstance(subject, str) or not subject or subject != subject.strip() or len(subject) > 128:
        raise HTTPException(403, "Account is not provisioned.")
    return VerifiedPrincipal(subject, "forge/invocation-token", app_id)


def router(sessions, tenant):
    routes = APIRouter(prefix="/forge/cases")

    @routes.post("/pilot")
    def pilot(response: Response, principal=Depends(forge_identity)):
        response.headers["Cache-Control"] = "no-store"
        with sessions.begin() as session:
            try:
                return open_pilot_case(session, principal, tenant)
            except EvidenceIntegrityError:
                raise HTTPException(409, "Stored bytes failed verification.") from None

    @routes.get("/{case_id}/receipts")
    def lookup(case_id: UUID, response: Response, principal=Depends(forge_identity)):
        response.headers["Cache-Control"] = "no-store"
        with sessions.begin() as session:
            ctx = require_context(session, principal, tenant, "evidence.read")
            digests = session.scalars(select(CaseEvidence.digest).where(
                CaseEvidence.tenant_id == ctx.tenant_id, CaseEvidence.case_id == str(case_id)
            ).order_by(CaseEvidence.created_at.desc(), CaseEvidence.digest).limit(20)).all()
        return {"receipts": [{"schema":"fraudshield-receipt-v1", "case_id":str(case_id),
                              "sha256":digest} for digest in digests]}

    def verify_original(case_id, digest, response, principal):
        response.headers["Cache-Control"] = "no-store"
        with sessions.begin() as session:
            try:
                check_original(session, principal, tenant, str(case_id), digest)
            except LookupError:
                raise HTTPException(404, "Evidence unavailable.") from None
            except ValueError:
                raise HTTPException(409, "Stored bytes failed verification.") from None
        return {"case_id":str(case_id), "sha256":digest, "verified":True,
                "checked_at":datetime.now(timezone.utc).isoformat()}
    @routes.post("/{case_id}/receipts/{digest}/verify")
    def verify(case_id: UUID, response: Response, digest: str = Path(pattern=r"^[0-9a-f]{64}$"),
               principal=Depends(forge_identity)):
        return verify_original(case_id, digest, response, principal)

    @routes.post("/{case_id}/receipts/{digest}/report-verify")
    def verify_report(case_id: UUID, response: Response, digest: str = Path(pattern=r"^[0-9a-f]{64}$"),
                      principal=Depends(report_identity)):
        return verify_original(case_id, digest, response, principal)

    return routes
