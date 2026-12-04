import tempfile
import unittest
from pathlib import Path

from scripts.benchmark_external_card_signals import benchmark, outcomes


class ExternalCardBenchmarkTests(unittest.TestCase):
    def test_routes_separate_manual_referrals_from_automatic_detection(self):
        rows = [{"is_fraud": label} for label in ("1", "0", "1", "0", "1", "0")]
        result = outcomes(rows, ["alert", "alert", "manual", "manual", "outside", "outside"])
        self.assertEqual(result, {"fraud_alerted": 1, "false_alerts": 1, "fraud_manual_only": 1,
                                  "legitimate_manual_only": 1, "fraud_outside_queue": 1,
                                  "total_queued": 4, "total": 6})
        with self.assertRaises(ValueError):
            outcomes(rows, ["manual"])

    def test_unrecognized_snapshot_rejected_before_training(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.csv"
            path.write_bytes(b"other data")
            with self.assertRaisesRegex(ValueError, "digest"):
                benchmark(path)
