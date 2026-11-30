"""Render-only launcher: configure OIDC without committing credentials."""
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit
from uuid import UUID

from sqlalchemy.engine import make_url
from enterprise_core.database import make_engine
from enterprise_core.deployment import validate_runtime_database


def required(name):
    value = os.environ.get(name, "")
    if not value or value != value.strip():
        raise RuntimeError(f"Missing required setting: {name}")
    return value


def main():
    if required("FRAUDSHIELD_ENTERPRISE_AUTH_ENABLED").lower() != "true":
        raise RuntimeError("Enterprise authentication must remain enabled.")
    issuer = required("FRAUDSHIELD_OIDC_ISSUER")
    origin = required("RENDER_EXTERNAL_URL").rstrip("/")
    for url in (issuer, origin):
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("", "/"):
            raise RuntimeError("Invalid HTTPS origin or issuer.")
    if not issuer.endswith("/"):
        raise RuntimeError("OIDC issuer must end with a slash.")
    UUID(required("FRAUDSHIELD_DEFAULT_TENANT_ID"))
    organization = required("FRAUDSHIELD_AUTH0_ORGANIZATION")
    database = make_url(required("FRAUDSHIELD_DATABASE_URL"))
    if database.drivername == "postgresql":
        database = database.set(drivername="postgresql+psycopg")
    if database.drivername != "postgresql+psycopg" or not database.host or database.query.get("sslmode") not in ("require", "verify-ca", "verify-full"):
        raise RuntimeError("A TLS-protected PostgreSQL psycopg connection is required.")
    os.environ["FRAUDSHIELD_DATABASE_URL"] = database.render_as_string(hide_password=False)
    port = int(required("PORT"))
    if not 1 <= port <= 65535:
        raise RuntimeError("Invalid service port.")
    engine = make_engine()
    try:
        validate_runtime_database(engine)
    finally:
        engine.dispose()
    settings = {
        "redirect_uri": origin + "/oauth2callback",
        "cookie_secret": required("FRAUDSHIELD_COOKIE_SECRET"),
        "client_id": required("FRAUDSHIELD_OIDC_AUDIENCE"),
        "client_secret": required("FRAUDSHIELD_OIDC_CLIENT_SECRET"),
        "server_metadata_url": issuer + ".well-known/openid-configuration",
    }
    if len(settings["cookie_secret"]) < 32:
        raise RuntimeError("Cookie secret is too short.")
    content = "[auth]\n" + "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in settings.items())
    content += "[auth.client_kwargs]\norganization = " + json.dumps(organization, ensure_ascii=False) + "\n"
    path = Path(".streamlit/secrets.toml")
    path.parent.mkdir(exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        os.fchmod(handle.fileno(), 0o600)
        handle.write(content)
    os.execv(sys.executable, [sys.executable, "-m", "streamlit", "run", "app.py",
                              "--server.address=0.0.0.0", f"--server.port={port}"])


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Never dump credentials or database exception text to hosting logs.
        sys.exit("Secure deployment preflight failed. Check configuration and database grants.")
