import unittest

from enterprise_core.intake_coverage import coverage


class IntakeCoverageTests(unittest.TestCase):
    def test_mutually_exclusive_results_without_coercion_or_identifiers(self):
        rows = [{"amount": "10", "currency": code} for code in ("USD", "EUR", "USDT")]
        rows.extend([dict(rows[0], reference="private"), dict(rows[0], new_account=True,
                     country_mismatch=False, unusual_activity=False)])
        self.assertEqual(coverage(rows), {"total": 5, "scored": 1, "outcomes": {
            "missing_indicators": 1, "unsupported_currency": 1, "invalid_currency_format": 1,
            "invalid_transaction": 1, "scored": 1}})
        with self.assertRaises(ValueError):
            coverage([])
