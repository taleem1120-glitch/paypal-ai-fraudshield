import unittest
import numpy as np
from research.behavioral_stress import conditional_precision,upper_binomial,lower_binomial,review_threshold,review_metrics

class StressTests(unittest.TestCase):
    def test_prevalence(self):
        self.assertAlmostEqual(conditional_precision(.5,.001,.001),.5*.001/(.5*.001+.001*.999))
        self.assertLess(conditional_precision(.5,.001,.001),conditional_precision(.5,.001,.01))
    def test_zero_false_alert_uncertainty(self):
        self.assertGreater(upper_binomial(0,10000),0)
        self.assertEqual(lower_binomial(0,100),0)
    def test_invalid_counts(self):
        with self.assertRaises(ValueError): upper_binomial(11,10)
    def test_review_budget_and_ties(self):
        s=np.linspace(0,1,100)
        y=np.ones(100,dtype=int)
        t=review_threshold(y,s,1)
        self.assertEqual(review_metrics(y,s,1,t)["combined_routing_fraction"],.02)
        s[-3:]=1
        self.assertEqual(review_threshold(y,s,1),1) # high tier can already exceed budget
    def test_review_not_double_counted(self):
        a=review_metrics(np.array([1,0,1,0]),np.array([.9,.8,.7,.1]),.9,.7)
        self.assertEqual(a["additional_review_count"],2)
        self.assertEqual(a["additional_fraud_in_review"],1)
        self.assertEqual(a["combined_fraud_routed_fraction"],1)

if __name__=="__main__": unittest.main()
