#!/usr/bin/env bash
set -euo pipefail
: "${FORGE_EMAIL:?Configure Forge account email securely}"
: "${FORGE_API_TOKEN:?Configure scoped Forge API token securely}"
: "${FRAUDSHIELD_FORGE_APP_ID:?Registered app ARI required}"
: "${FRAUDSHIELD_FORGE_REMOTE_URL:?Hosted HTTPS evidence API required}"
python3 - <<'PY'
import os, re
from urllib.parse import urlsplit
app = os.environ["FRAUDSHIELD_FORGE_APP_ID"]
if not re.fullmatch(r"ari:cloud:ecosystem::app/[0-9a-fA-F-]{36}", app):
    raise SystemExit("Invalid app ARI")
url = urlsplit(os.environ["FRAUDSHIELD_FORGE_REMOTE_URL"])
if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment or url.path not in ("", "/"):
    raise SystemExit("Use an HTTPS origin without credentials or path")
if url.hostname in ("localhost", "evidence.example.com") or url.hostname.endswith((".invalid", ".example")):
    raise SystemExit("A real hosted remote is required")
PY
cd "$(dirname "$0")/../forge"
npm ci --ignore-scripts --no-audit --no-fund
npm test
npm audit --audit-level=high
forge lint
forge deploy --environment development --non-interactive
# Installation is deliberately separate: verify site, remote and consent first.
echo "Development deployment complete. Install only on the authorized pilot site."
