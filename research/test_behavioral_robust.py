import unittest
import numpy as np
from research.behavioral_robust import choose_robust

class RobustThresholdTests(unittest.TestCase):
    def test_single_threshold_across_modes(self):
        y=np.array([1,1,1,0,0,0])
        refs={m:{"recall":.1,"fpr":0.} for m in ("a","b")}
        r=choose_robust(y,{"a":np.array([.9,.8,.7,.1,.2,.3]),
                           "b":np.array([.8,.7,.6,.2,.3,.4])},refs)
        self.assertEqual(r["worst_recall"],1.)
        self.assertEqual(r["threshold"],.6)
    def test_bad_mode_blocks_promotion(self):
        y=np.array([1,1,0,0])
        ref={m:{"recall":0.,"fpr":0.} for m in ("a","b")}
        self.assertIsNone(choose_robust(y,{"a":np.array([.9,.8,.2,.1]),
                                       "b":np.array([.2,.1,.9,.8])},ref))
    def test_ties_never_split(self):
        y=np.array([1,0,1,0])
        self.assertIsNone(choose_robust(y,{"a":np.array([.9,.9,.8,.8])},
                                     {"a":{"recall":0.,"fpr":1.}}))
    def test_invalid_scores(self):
        with self.assertRaises(ValueError):
            choose_robust(np.array([1,0]),{"a":np.array([np.nan,.1])},
                          {"a":{"recall":0.,"fpr":0.}})
if __name__=="__main__": unittest.main()
