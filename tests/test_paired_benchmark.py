import hashlib
import json
import unittest
from scripts.benchmark_fraud import compare


class PairedBenchmarkTests(unittest.TestCase):
    def test_paired_metrics_and_digest(self):
        rows = [
            dict(currency="USD", verified_fraud="true", candidate="true", baseline="false"),
            dict(currency="USD", verified_fraud="false", candidate="false", baseline="true"),
            dict(currency="IQD", verified_fraud="true", candidate="abstain", baseline="true"),
        ]
        result = compare(rows)
        p = result["payload"]
        self.assertEqual(p["candidate"]["overall"]["coverage"], 2/3)
        self.assertEqual(p["candidate"]["overall"]["precision"], 1)
        self.assertEqual(p["candidate"]["overall"]["recall_all_fraud"], .5)
        self.assertEqual(p["baseline"]["overall"]["recall_all_fraud"], .5)
        self.assertEqual(p["delta_candidate_minus_baseline"]["by_currency"]["USD"]["recall_all_fraud"], 1)
        self.assertIsNone(p["delta_candidate_minus_baseline"]["by_currency"]["IQD"]["precision"])
        raw = json.dumps(p, sort_keys=True, separators=(",", ":"), allow_nan=False)
        self.assertEqual(result["sha256"], hashlib.sha256(raw.encode()).hexdigest())
        self.assertEqual(result, compare(reversed(rows)))

    def test_invalid_rows(self):
        valid = dict(currency="USD", verified_fraud="true", candidate="true", baseline="false")
        for rows in ([], [valid | {"account": "private"}],
                     [valid | {"verified_fraud": "abstain"}],
                     [valid | {"candidate": "unknown"}],
                     [valid | {"currency": "usd"}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                compare(rows)
