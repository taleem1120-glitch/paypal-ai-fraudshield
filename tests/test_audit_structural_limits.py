import json
import unittest
from audit_reporting import calculate_sha256, create_audit_report, export_audit_json
from audit_verification import verify_uploaded_audit


def signed_content(document):
    return json.dumps({**document, "integrity": {
        "algorithm": "SHA-256", "digest": calculate_sha256(document)
    }}).encode("utf-8")


class AuditStructuralLimitsTests(unittest.TestCase):
    def test_excessive_depth_even_with_valid_digest(self):
        data = "leaf"
        for _ in range(40):
            data = {"nested": data}
        self.assertFalse(verify_uploaded_audit(signed_content({"data": data}))[0])

    def test_excessive_nodes_even_with_valid_digest(self):
        self.assertFalse(verify_uploaded_audit(
            signed_content({"data": [0] * 50001}))[0])

    def test_invalid_unicode_and_numbers(self):
        for raw in (b'{"x":1e999}', b'{"x":"\\ud800"}',
                    b'{"x":1,"x":2}'):
            self.assertFalse(verify_uploaded_audit(raw)[0])

    def test_unknown_self_hashed_schema_rejected(self):
        self.assertFalse(verify_uploaded_audit(
            signed_content({"schema": "legacy", "data": "دليل"}))[0])

    def test_generated_standard_report_supported(self):
        report = create_audit_report({"Source": "Synthetic demonstration",
                                      "Amount": "20", "Currency": "USD"},
                                     0, False, 0.1, "Low", "Review", [])
        self.assertTrue(verify_uploaded_audit(export_audit_json(report).encode())[0])

    def test_pilot_and_intake_supported(self):
        pilot = {"schema": "fraudshield-pilot-v1", "source": "synthetic pilot",
                 "assessment": {"source": "synthetic_manual_indicators",
                                "rule_score": 0, "reason_codes": []}}
        intake = {"schema": "fraudshield-intake-v1", "request_id": "sample",
                  "transaction": {"amount": "20", "currency": "USD",
                                  "country_mismatch": None, "new_account": False,
                                  "unusual_activity": False},
                  "assessment": {"policy": "manual-usd-v1", "input_source": "caller",
                                 "risk_band": "abstain", "reason_codes": []}}
        for report in (pilot, intake):
            self.assertTrue(verify_uploaded_audit(signed_content(report))[0])
            report["assessment"] = {}
            self.assertFalse(verify_uploaded_audit(signed_content(report))[0])

