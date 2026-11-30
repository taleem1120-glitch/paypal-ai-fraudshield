import unittest
from evaluation import evaluate_labeled_predictions


class EvaluationUncertaintyTests(unittest.TestCase):
    def test_abstention_cannot_inflate_population_recall(self):
        rows = [("USD", True, True), ("USD", True, None),
                ("USD", False, False), ("USD", False, True),
                ("USD", False, None)]
        m = evaluate_labeled_predictions(rows)["overall"]
        self.assertEqual(m["recall_decided"], 1)
        self.assertEqual(m["recall_all_fraud"], 0.5)
        self.assertEqual(m["fraud_coverage"], 0.5)
        self.assertAlmostEqual(m["legitimate_coverage"], 2/3)
        self.assertAlmostEqual(m["false_positive_rate_all_legitimate"], 1/3)
        self.assertEqual(m["false_positive_rate_decided"], 0.5)

    def test_all_abstentions(self):
        m = evaluate_labeled_predictions([("USD", True, None),
                                          ("EUR", False, None)])
        self.assertEqual(m["overall"]["coverage"], 0)
        self.assertEqual(m["overall"]["recall_all_fraud"], 0)
        self.assertIsNone(m["overall"]["precision"])
        self.assertIsNone(m["overall"]["wilson_95"]["precision"])
        self.assertIsNone(m["by_currency"]["EUR"]["recall_all_fraud"])

    def test_wilson_small_sample_not_certainty(self):
        m = evaluate_labeled_predictions([("USD", True, True)] )["overall"]
        lo, hi = m["wilson_95"]["precision"]
        self.assertAlmostEqual(lo, 0.2065493144, places=8)
        self.assertAlmostEqual(hi, 1.0)
        large = evaluate_labeled_predictions([("USD", True, True)] * 100)["overall"]
        self.assertGreater(large["wilson_95"]["precision"][0], lo)

    def test_reject_ambiguous_labels(self):
        for row in [("usd", True, True), ("USD", 1, True), ("USD", True, 0)]:
            with self.assertRaises(ValueError):
                evaluate_labeled_predictions([row])


if __name__ == "__main__":
    unittest.main()
