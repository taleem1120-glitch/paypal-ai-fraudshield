import unittest

from evaluation import evaluate_labeled_predictions


class LabeledEvaluationTests(unittest.TestCase):
    def test_counts_and_abstention(self):
        result = evaluate_labeled_predictions([
            ("USD", True, True), ("USD", False, True),
            ("USD", False, False), ("USD", True, False),
            ("USD", True, None), ("IQD", False, None),
        ])
        overall = result["overall"]
        self.assertEqual(overall["total"], 6)
        self.assertEqual(overall["coverage"], 4 / 6)
        self.assertEqual(overall["precision"], 0.5)
        self.assertEqual(overall["recall_decided"], 0.5)
        self.assertEqual(overall["recall_all_fraud"], 1 / 3)
        self.assertEqual(overall["false_positive_rate_decided"], 0.5)
        self.assertEqual(overall["f1_decided"], 0.5)
        self.assertEqual(result["by_currency"]["IQD"]["coverage"], 0)
        self.assertIsNone(result["by_currency"]["IQD"]["precision"])

    def test_invalid_records(self):
        for rows in ([], [("usd", True, True)], [("USD", 1, True)],
                     [("USD", True, 1)], [("USD", None, False)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                evaluate_labeled_predictions(rows)

    def test_all_abstained(self):
        result = evaluate_labeled_predictions([("USD", True, None)])["overall"]
        self.assertEqual(result["recall_all_fraud"], 0)
        self.assertIsNone(result["recall_decided"])
        self.assertEqual(result["abstained_fraud"], 1)
