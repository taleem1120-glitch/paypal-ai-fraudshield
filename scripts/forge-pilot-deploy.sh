#!/usr/bin/env bash
set -euo pipefail
: "${FORGE_EMAIL:?Configure Forge account email securely}"
: "${FORGE_API_TOKEN:?Configure scoped Forge API token securely}"
: "${FRAUDSHIELD_FORGE_APP_ID:?Registered app ARI required}"
: "${FRAUDSHIELD_FORGE_REMOTE_URL:?Hosted HTTPS evidence API required}"
python3 - <<'PY'
import os, re
from uuid import UUID
from urllib.parse import urlsplit
app = os.environ["FRAUDSHIELD_FORGE_APP_ID"]
if not re.fullmatch(r"ari:cloud:ecosystem::app/[0-9a-fA-F-]{36}", app):
    raise SystemExit("Invalid app ARI")
try:
    app_uuid = UUID(app.rsplit("/", 1)[1])
except ValueError:
    raise SystemExit("Invalid app UUID") from None
if app_uuid.int in (0, 0x40008000000000000001):
    raise SystemExit("Placeholder app UUID is not allowed")
url = urlsplit(os.environ["FRAUDSHIELD_FORGE_REMOTE_URL"])
if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment or url.path not in ("", "/"):
    raise SystemExit("Use an HTTPS origin without credentials or path")
if url.hostname in ("localhost", "evidence.example.com") or url.hostname.endswith((".invalid", ".example")):
    raise SystemExit("A real hosted remote is required")
PY
# Read-only boundary probes; do not inherit user curl configuration.
origin="${FRAUDSHIELD_FORGE_REMOTE_URL%/}"
sentinel="00000000-0000-4000-8000-000000000001"
for route in "/cases" "/forge/cases/$sentinel/receipts"; do
    for auth in "" "Authorization: Basic invalid"; do
        headers=()
        if [ -n "$auth" ]; then headers=(--header "$auth"); fi
        status=$(curl -q --silent --show-error --max-time 15 --proto '=https' \
            --output /dev/null --write-out '%{http_code}' "${headers[@]}" "$origin$route")
        if [ "$status" != 401 ]; then
            echo "Remote preflight failed: expected HTTP 401 at read boundary."
            exit 1
        fi
    done
done
curl -q --silent --show-error --fail --max-time 15 --max-filesize 1048576 --proto '=https' \
    "$origin/openapi.json" | python3 "$(dirname "$0")/check_forge_remote_contract.py"
cd "$(dirname "$0")/../forge"
npm ci --ignore-scripts --no-audit --no-fund
npm test
npm audit --audit-level=high
forge lint
forge deploy --environment development --non-interactive
# Installation is deliberately separate: verify site, remote and consent first.
echo "Development deployment complete. Install only on the authorized pilot site."
