import itertools
import subprocess
import sys
import unittest

from pydantic import ValidationError
from enterprise_core.transaction_policy import TransactionInput, assess, preview_assessment


class OfflinePolicyTests(unittest.TestCase):
    def test_full_rule_matrix(self):
        for amount, flags in itertools.product(("0", "1000", "1000.01", "999999999.99"),
                                               itertools.product((False, True), repeat=3)):
            tx = TransactionInput(amount=amount, currency="USD", country_mismatch=flags[0],
                                  new_account=flags[1], unusual_activity=flags[2])
            expected = (25 if amount in ("1000.01", "999999999.99") else 0) + sum(
                weight for flag, weight in zip(flags, (30, 20, 25)) if flag)
            self.assertEqual(assess(tx)["rule_score"], expected)
            self.assertEqual(preview_assessment(tx)["possible_rule_scores"],
                             {"minimum": expected, "maximum": expected})

    def test_missing_indicators(self):
        tx = TransactionInput(amount="1000.01", currency="USD", country_mismatch=True)
        self.assertIsNone(assess(tx)["rule_score"])
        self.assertEqual(preview_assessment(tx)["possible_rule_scores"], {"minimum": 55, "maximum": 100})

    def test_unsupported_currency(self):
        tx = TransactionInput(amount="10", currency="IQD")
        self.assertEqual(assess(tx)["reason_codes"], ["unsupported_currency", "missing_indicators"])
        self.assertIsNone(preview_assessment(tx)["possible_rule_scores"])

    def test_strict_inputs(self):
        for changes in ({"amount": 10}, {"amount": "01"}, {"amount": "-1"},
                        {"amount": "1.001"}, {"currency": "usd"}, {"new_account": 1},
                        {"extra": "private"}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                TransactionInput.model_validate({"amount": "10", "currency": "USD", **changes})

    def test_no_hosted_imports(self):
        code = ("import sys; from enterprise_core import transaction_policy; "
                "assert not any(n in sys.modules for n in "
                "('auth0_api_python', 'fastapi', 'sqlalchemy', 'enterprise_core.api'))")
        subprocess.run([sys.executable, "-c", code], check=True)
