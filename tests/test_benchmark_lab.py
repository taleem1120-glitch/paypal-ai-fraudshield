import unittest
import numpy as np
import pandas as pd
from enterprise_core.benchmark_lab import benchmark, FEATURES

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
        self.assertEqual(set(report["models"]),{"amount_only","logistic","hist_gradient_boosting"})
        for m in report["models"].values():
            self.assertTrue(0<=m["average_precision"]<=1)
            self.assertEqual(m["metrics"]["total"],60)
    def test_invalid_provenance_and_schema(self):
        with self.assertRaises(ValueError):
            benchmark(self.fixture(),provenance="unknown")
        with self.assertRaises(ValueError):
            benchmark(b"Time,Class\n1,0",provenance="synthetic")
