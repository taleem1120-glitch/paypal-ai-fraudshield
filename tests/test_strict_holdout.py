import json
import unittest
from uuid import UUID

from enterprise_core.strict_holdout import evaluate_strict


def uid(n):
    return str(UUID(int=n))


class StrictHoldoutTests(unittest.TestCase):
    def setUp(self):
        self.row = {"id": uid(1), "group_id": uid(2),
                    "observed_at": "2026-02-01T12:00:00Z",
                    "features_available_at": "2026-02-01T12:00:00Z",
                    "label_finalized_at": "2026-03-01T12:00:00Z",
                    "label": True,
                    "transaction": {"amount": "100", "currency": "USD"}}
        self.manifest = json.dumps([uid(3)]).encode()

    def evaluate(self, raw=None, manifest=None, **overrides):
        kwargs = dict(cutoff="2026-01-01T00:00:00Z",
                      as_of="2026-04-01T00:00:00Z", maturity_days=30,
                      provenance="synthetic")
        kwargs.update(overrides)
        return evaluate_strict(
            json.dumps(self.row).encode() if raw is None else raw,
            self.manifest if manifest is None else manifest, **kwargs)

    def test_valid_abstention_and_privacy(self):
        result = self.evaluate()
        self.assertEqual(result["overall"]["policy"]["abstain_fraud"], 1)
        self.assertEqual(result["protocol_checks"]["declared_group_overlap"], 0)
        self.assertFalse(result["protocol_checks"]["provenance_independently_verified"])
        self.assertNotIn(uid(2), json.dumps(result))
        self.assertNotIn(uid(1), json.dumps(result))

    def test_group_overlap(self):
        with self.assertRaises(ValueError):
            self.evaluate(manifest=json.dumps([uid(2)]).encode())

    def test_future_features(self):
        self.row["features_available_at"] = "2026-02-02T00:00:00Z"
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_immature_outcome(self):
        with self.assertRaises(ValueError):
            self.evaluate(maturity_days=90)

    def test_future_label(self):
        self.row["label_finalized_at"] = "2026-04-02T00:00:00Z"
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_label_before_observation(self):
        self.row["label_finalized_at"] = "2026-01-01T00:00:00Z"
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_duplicate_nested_key(self):
        raw = json.dumps(self.row).replace('"currency": "USD"', '"currency": "EUR", "currency": "USD"')
        with self.assertRaises(ValueError):
            self.evaluate(raw=raw.encode())

    def test_duplicate_rows(self):
        row = json.dumps(self.row).encode()
        with self.assertRaises(ValueError):
            self.evaluate(raw=row + b"\n" + row)

    def test_duplicate_manifest(self):
        with self.assertRaises(ValueError):
            self.evaluate(manifest=json.dumps([uid(3), uid(3)]).encode())

    def test_valid_related_holdout_rows(self):
        other = dict(self.row, id=uid(4), label=False)
        result = self.evaluate(raw=(json.dumps(self.row) + "\n" + json.dumps(other)).encode())
        self.assertEqual(result["protocol_checks"]["holdout_group_count"], 1)
        self.assertEqual(result["overall"]["policy"]["total"], 2)

    def test_group_uncertainty_integrated(self):
        rows = [dict(self.row, id=uid(i + 100), group_id=uid(i + 200),
                     label=(i % 2 == 0), transaction={"amount": "100", "currency": "USD",
                     "country_mismatch": True, "new_account": True, "unusual_activity": True})
                for i in range(20)]
        result = self.evaluate(raw="\n".join(map(json.dumps, rows)).encode())
        comparison = result["group_aware_comparison"]
        self.assertEqual(comparison["groups"], 20)
        self.assertEqual(comparison["recall_difference_interval"], [1.0, 1.0])
        self.assertEqual(comparison["false_alert_rate_difference_interval"], [1.0, 1.0])
        self.assertEqual(result["row_level_wilson_assumption"], "independent_rows_not_established")
