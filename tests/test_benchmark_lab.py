import unittest
import numpy as np
import pandas as pd
from enterprise_core.benchmark_lab import benchmark, FEATURES, high_confidence_threshold, selective_report, budget_threshold, budget_report, capacity_threshold, score_drift

class BenchmarkLabTests(unittest.TestCase):
    def fixture(self):
        rng=np.random.default_rng(42)
        n=300
        df=pd.DataFrame(rng.normal(size=(n,len(FEATURES))),columns=FEATURES)
        df["Amount"]=df.Amount.abs()
        df["Time"]=np.arange(n)
        df["Class"]=(np.arange(n)%7==0).astype(int)
        df["V1"]+=df.Class*2
        return df.to_csv(index=False).encode()
    def test_temporal_benchmark(self):
        report=benchmark(self.fixture(),provenance="synthetic")
        self.assertFalse(report["production_compatible"])
        self.assertEqual(report["split_counts"]["test"]["rows"],60)
        self.assertEqual(set(report["models"]),{"amount_only","logistic","hist_gradient_boosting","balanced_logistic","extra_trees","fixed_blend"})
        self.assertIn(report["validation_selected_model"],set(report["models"])-{"amount_only"})
        self.assertIsNone(report["models"]["fixed_blend"]["brier"])
        for m in report["models"].values():
            self.assertTrue(0<=m["average_precision"]<=1)
            self.assertEqual(m["metrics"]["total"],60)
    def test_invalid_provenance_and_schema(self):
        with self.assertRaises(ValueError):
            benchmark(self.fixture(),provenance="unknown")
        with self.assertRaises(ValueError):
            benchmark(b"Time,Class\n1,0",provenance="synthetic")

    def test_zero_false_alert_validation_with_ties(self):
        labels=[0,0,1,1]
        scores=[.1,.8,.8,.95]
        threshold=high_confidence_threshold(labels,scores)
        self.assertGreater(threshold,.8)
        self.assertLessEqual(threshold,.95)
        self.assertIsNone(high_confidence_threshold([0,1],[.9,.8]))

    def test_selective_report_counts_misses_and_shift(self):
        r=selective_report([0,0,1,1],[.1,.8,.8,.95],
                           [0,0,1,1,1],[.99,.2,.95,.7,.1],.5)
        self.assertEqual(r["alert_metrics"]["fp"],1)
        self.assertEqual(r["alert_metrics"]["tp"],1)
        self.assertEqual(r["review_only_fraud"],1)
        self.assertEqual(r["low_risk_fraud"],1)
        self.assertEqual(r["triage_metrics"]["fn"],1)
        self.assertIsNone(r["zero_fp_one_sided_95_upper"])

    def test_zero_alerts_not_success(self):
        r=selective_report([0,1],[.9,.8],[0,1],[.1,.8],.5)
        self.assertTrue(r["zero_alerts_is_not_success"])
        self.assertEqual(r["alert_metrics"]["recall_all_fraud"],0)
        self.assertEqual(r["review_only_fraud"],1)
        self.assertGreater(r["zero_fp_one_sided_95_upper"],0)

    def test_budget_respects_ties_and_capacity(self):
        self.assertIsNone(budget_threshold([0,1,0,1],[.9,.9,.1,.8],max_false_positive_rate=0,max_review_fraction=.5))
        self.assertEqual(budget_threshold([0,1,0,1],[.1,.9,.2,.8],max_false_positive_rate=0,max_review_fraction=.25),.9)
        self.assertEqual(budget_threshold([0,1,0,1],[.1,.9,.2,.8],max_false_positive_rate=0,max_review_fraction=.5),.8)

    def test_budget_does_not_hide_holdout_false_alerts(self):
        y=[0]*2000+[1]*20
        s=[.1]*2000+[.9]*20
        r=budget_report(y,s,[0,1,1],[.95,.9,.1],.5)
        self.assertEqual(r["validation_fp"],0)
        self.assertEqual(r["alert_metrics"]["fp"],1)
        self.assertEqual(r["missed_fraud_after_review"],1)
        self.assertTrue(r["research_only"])

    def test_budget_rejects_invalid_inputs(self):
        for y,s in [([0,0],[.1,.2]),([0,1],[.1,float("nan")]),([0,1],[.1])]:
            with self.assertRaises(ValueError):
                budget_threshold(y,s)

    def test_capacity_threshold_does_not_split_ties(self):
        self.assertIsNone(capacity_threshold([.9,.9,.1,.0],.25))
        self.assertEqual(capacity_threshold([.9,.9,.1,.0],.5),.9)
        self.assertEqual(capacity_threshold([.9,.8,.1,.0],.25),.9)

    def test_review_capacity_and_holdout_shift_are_visible(self):
        r=budget_report([0,0,1,1],[.1,.2,.8,.9],[0,1,1],[.99,.95,.01],None)
        self.assertEqual(r["review_only"],0)
        self.assertEqual(r["missed_fraud_after_review"],2)
        self.assertEqual(r["validation_combined_workload"],0)

    def test_score_drift_frozen_boundaries(self):
        ref=np.arange(100,dtype=float)
        same=score_drift(ref,ref)
        shifted=score_drift(ref,ref+100)
        self.assertEqual(same["total_variation"],0)
        self.assertGreater(shifted["total_variation"],.8)
        self.assertEqual(shifted["above_reference_max"],100)
        self.assertEqual(sum(shifted["current_counts"]),100)

    def test_drift_handles_ties_and_rejects_nonfinite(self):
        r=score_drift([1,1,1],[0,1,2])
        self.assertEqual(sum(r["current_counts"]),3)
        self.assertEqual(r["below_reference_min"],1)
        self.assertEqual(r["above_reference_max"],1)
        with self.assertRaises(ValueError):score_drift([1],[float("nan")])
