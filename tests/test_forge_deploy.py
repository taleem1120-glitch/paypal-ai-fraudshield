import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/forge-pilot-deploy.sh"


class ForgeDeployTests(unittest.TestCase):
    def run_preflight(self, *, status="401", changes=None, schema=None, fail_at=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / "calls"
            if schema is None:
                schema = json.dumps({"paths": {
                    "/cases": {"get": {}},
                    "/forge/cases/pilot": {"post": {}},
                    "/forge/cases/{case_id}/receipts": {"get": {}},
                    "/forge/cases/{case_id}/receipts/{digest}/verify": {"post": {}},
                    "/forge/cases/{case_id}/receipts/{digest}/report-verify": {"post": {}},
                }})
            for name, body in {
                "curl": 'printf "curl %s\\n" "$*" >> "$CALL_LOG"; case "$*" in *openapi.json) printf "%s" "$MOCK_SCHEMA";; *) n=$(wc -l < "$CALL_LOG"); if [ "$n" = "$MOCK_FAIL_AT" ]; then printf 200; else printf "%s" "$MOCK_STATUS"; fi;; esac',
                "npm": 'printf "npm %s\\n" "$*" >> "$CALL_LOG"',
                "forge": 'printf "forge %s\\n" "$*" >> "$CALL_LOG"',
            }.items():
                executable = root / name
                executable.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
                executable.chmod(0o700)
            env = dict(os.environ, PATH=str(root)+os.pathsep+os.environ["PATH"],
                       CALL_LOG=str(log), MOCK_STATUS=status, MOCK_SCHEMA=schema, MOCK_FAIL_AT=str(fail_at or 0),
                       FORGE_EMAIL="synthetic@example.invalid", FORGE_API_TOKEN="synthetic-only",
                       FRAUDSHIELD_FORGE_APP_ID="ari:cloud:ecosystem::app/12345678-1234-4234-8234-123456789abc",
                       FRAUDSHIELD_FORGE_REMOTE_URL="https://pilot.test")
            env.update(changes or {})
            result = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True,
                                    text=True, timeout=15)
            return result, log.read_text().splitlines() if log.exists() else []

    def test_successful_mock_sequence(self):
        result, calls = self.run_preflight()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls[5:], ["npm ci --ignore-scripts --no-audit --no-fund",
                                 "npm test", "npm audit --audit-level=high",
                                 "forge lint", "forge deploy --environment development --non-interactive"])
        self.assertEqual(len(calls), 10)
        for i, route in enumerate(("/cases", "/forge/cases/00000000-0000-4000-8000-000000000001/receipts")):
            for j in (0, 1):
                call = calls[i*2+j]
                self.assertTrue(call.startswith("curl -q "))
                self.assertTrue(call.endswith("https://pilot.test"+route))
                self.assertEqual("Authorization: Basic invalid" in call, bool(j))
        self.assertTrue(calls[4].endswith("/openapi.json"))

    def test_remote_refusal(self):
        for status in ("200", "403", "404", "500", "000"):
            with self.subTest(status=status):
                result, calls = self.run_preflight(status=status)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(len(calls), 1)
                self.assertTrue(calls[0].startswith("curl -q "))

    def test_each_read_boundary_failure_blocks_deployment(self):
        for n in range(1, 5):
            with self.subTest(probe=n):
                result, calls = self.run_preflight(fail_at=n)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(len(calls), n)
                self.assertTrue(all(c.startswith("curl -q ") for c in calls))

    def test_unrelated_or_incomplete_remote_never_deploys(self):
        for schema in ("not JSON", "[]", '{"paths":{},"paths":{}}', '{"paths":{"/cases":{"post":{}}}}',
                       '{"paths":{"/cases":{"get":{}}}}'):
            with self.subTest(schema=schema):
                result, calls = self.run_preflight(schema=schema)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(len(calls), 5)
                self.assertTrue(all(c.startswith("curl -q ") for c in calls))

    def test_invalid_configuration(self):
        for changes in (
            {"FORGE_API_TOKEN": ""},
            {"FRAUDSHIELD_FORGE_APP_ID": "invalid"},
            {"FRAUDSHIELD_FORGE_APP_ID": "ari:cloud:ecosystem::app/00000000-0000-4000-8000-000000000001"},
            {"FRAUDSHIELD_FORGE_REMOTE_URL": "http://pilot.test"},
            {"FRAUDSHIELD_FORGE_REMOTE_URL": "https://pilot.test/path"},
            {"FRAUDSHIELD_FORGE_REMOTE_URL": "https://user:pass@pilot.test"},
            {"FRAUDSHIELD_FORGE_REMOTE_URL": "https://evidence.example.com"},
        ):
            with self.subTest(changes=changes):
                result, calls = self.run_preflight(changes=changes)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(calls, [])
                self.assertNotIn("synthetic-only", result.stderr)
