import unittest
import numpy as np
from research.behavioral_ensemble import choose, mix, passes

class EnsembleTests(unittest.TestCase):
    def test_retains_frozen_recall(self):
        y=np.array([1,1,1,0,0,0])
        s={"clean":np.array([.9,.8,.1,.3,.2,.4])}
        rules={"clean":{"recall":.1,"fpr":0.}}
        frozen={"clean":{"recall":1.,"fpr":0.}}
        self.assertIsNone(choose(y,s,rules,frozen))
        frozen["clean"]["recall"]=.5
        self.assertEqual(choose(y,s,rules,frozen)["worst_recall"],2/3)
    def test_one_mode_can_block(self):
        y=np.array([1,1,0,0])
        ref={m:{"recall":0.,"fpr":0.} for m in ("a","b")}
        self.assertIsNone(choose(y,{"a":np.array([.9,.8,.1,.2]),"b":np.array([.1,.2,.8,.9])},ref,ref))
    def test_mix_and_gates(self):
        np.testing.assert_allclose(mix(np.array([0.,1.]),np.array([1.,0.]),.25),[.25,.75])
        self.assertFalse(passes({"precision":.99,"recall":.2,"fpr":0.},
                                {"recall":.1,"fpr":.1},{"recall":.3,"fpr":.1}))
        self.assertTrue(passes({"precision":.99,"recall":.4,"fpr":0.},
                                {"recall":.1,"fpr":.1},{"recall":.3,"fpr":.1}))
    def test_ties_and_invalid(self):
        y=np.array([1,0])
        ref={"a":{"recall":0.,"fpr":1.}}
        self.assertIsNone(choose(y,{"a":np.array([.9,.9])},ref,ref))
        with self.assertRaises(ValueError): choose(y,{"a":np.array([np.nan,.1])},ref,ref)
if __name__=="__main__": unittest.main()
