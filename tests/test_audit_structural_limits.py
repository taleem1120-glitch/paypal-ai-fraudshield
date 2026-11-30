import json
import unittest
from audit_reporting import calculate_sha256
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

    def test_ordinary_digest_remains_supported(self):
        self.assertTrue(verify_uploaded_audit(
            signed_content({"schema": "legacy", "data": "دليل"}))[0])
