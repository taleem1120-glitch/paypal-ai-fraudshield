"""Regression checks for the Render deployment bootstrap (no live secrets)."""
import os
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch, Mock

from deploy import render_streamlit as launcher


class RenderBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.settings = {
            "FRAUDSHIELD_ENTERPRISE_AUTH_ENABLED": "true",
            "FRAUDSHIELD_OIDC_ISSUER": "https://pilot.invalid/",
            "RENDER_EXTERNAL_URL": "https://workbench.invalid",
            "FRAUDSHIELD_DEFAULT_TENANT_ID": "00000000-0000-4000-8000-000000000001",
            "FRAUDSHIELD_AUTH0_ORGANIZATION": "org_test",
            "FRAUDSHIELD_DATABASE_URL": "postgresql://app:fictional@db.invalid/db?sslmode=require",
            "FRAUDSHIELD_COOKIE_SECRET": "x" * 48,
            "FRAUDSHIELD_OIDC_AUDIENCE": "fictional-client",
            "FRAUDSHIELD_OIDC_CLIENT_SECRET": "fictional-secret",
            "PORT": "10000",
        }

    def test_auth_cannot_be_disabled(self):
        with patch.dict(os.environ, {**self.settings, "FRAUDSHIELD_ENTERPRISE_AUTH_ENABLED": "false"}, clear=True):
            with patch.object(launcher, "make_engine") as engine:
                with self.assertRaises(RuntimeError):
                    launcher.main()
                engine.assert_not_called()

    def test_insecure_database_is_rejected(self):
        with patch.dict(os.environ, {**self.settings, "FRAUDSHIELD_DATABASE_URL": "postgresql://app:fictional@db.invalid/db?sslmode=disable"}, clear=True):
            with patch.object(launcher, "make_engine") as engine:
                with self.assertRaises(RuntimeError):
                    launcher.main()
                engine.assert_not_called()

    def test_preflight_failure_prevents_launch(self):
        with patch.dict(os.environ, self.settings, clear=True):
            with patch.object(launcher, "make_engine", return_value=Mock()) as engine, patch.object(launcher, "validate_runtime_database", side_effect=RuntimeError("invalid grants")), patch.object(launcher.os, "execv") as execute:
                with self.assertRaises(RuntimeError):
                    launcher.main()
                engine.return_value.dispose.assert_called_once()
                execute.assert_not_called()

    def test_invalid_port_rejected_before_database_access(self):
        for port in ("0", "65536", "not-a-port"):
            with self.subTest(port=port), patch.dict(os.environ, {**self.settings, "PORT": port}, clear=True):
                with patch.object(launcher, "make_engine") as engine:
                    with self.assertRaises((ValueError, RuntimeError)):
                        launcher.main()
                    engine.assert_not_called()

    def test_ambiguous_secret_rejected(self):
        with patch.dict(os.environ, {"EXAMPLE_SECRET": " secret "}, clear=True):
            with self.assertRaises(RuntimeError):
                launcher.required("EXAMPLE_SECRET")

    def test_secure_configuration_and_start(self):
        previous = os.getcwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                with patch.dict(os.environ, self.settings, clear=True):
                    with patch.object(launcher, "make_engine", return_value=Mock()), patch.object(launcher, "validate_runtime_database") as validate, patch.object(launcher.os, "execv") as execute:
                        launcher.main()
                        validate.assert_called_once()
                        self.assertTrue(os.environ["FRAUDSHIELD_DATABASE_URL"].startswith("postgresql+psycopg://"))
                        config = Path(".streamlit/secrets.toml")
                        self.assertEqual(config.stat().st_mode & 0o777, 0o600)
                        auth = tomllib.loads(config.read_text())["auth"]
                        self.assertEqual(auth["redirect_uri"], "https://workbench.invalid/oauth2callback")
                        self.assertEqual(auth["client_kwargs"]["organization"], "org_test")
                        self.assertEqual(auth["server_metadata_url"], "https://pilot.invalid/.well-known/openid-configuration")
                        self.assertIn("--server.port=10000", execute.call_args.args[1])
            finally:
                os.chdir(previous)


if __name__ == "__main__":
    unittest.main()
