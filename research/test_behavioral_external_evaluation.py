import unittest
import numpy as np
from research.behavioral_external_evaluation import metrics, choose, evaluate
from research.test_behavioral_data_intake import row, raw
from research.behavioral_data_intake import parse

class ExternalTests(unittest.TestCase):
    def test_abstention_counts_against_recall(self):
        r=metrics(np.array([1,1,0,0]),np.array([.9,.1,.8,.1]),.85,3,5)
        self.assertEqual(r["recall"],1/3)
        self.assertEqual(r["coverage"],.8)
        self.assertEqual(r["fraud_not_detected_total"],2)
    def test_no_alert_precision_undefined(self):
        r=metrics(np.array([1,0]),np.array([.1,.1]),.9,1,2)
        self.assertIsNone(r["precision"])
    def test_tied_scores_not_split(self):
        y=np.array([1,1,0,0])
        self.assertIsNone(choose(y,np.array([.9,.9,.9,.1]),
             {"precision":.8,"recall":.3,"fpr":.1},2,4))
    def test_floor_is_not_relaxed(self):
        y=np.array([1]*18+[0]*2+[1]*12+[0]*40)
        scores=np.array([.9]*20+[.1]*52)
        self.assertIsNone(choose(y,scores,{"precision":.5,"recall":.1,"fpr":.2},30,72))
    def test_reject_insufficient_mature_labels(self):
        with self.assertRaisesRegex(ValueError,"insufficient"):
            evaluate(parse(raw([row("a",10)])),(30,40,50))
    def test_pipeline_smoke(self):
        records=[]
        for p in range(3):
            for i in range(360):
                fraud=i%6==0
                t=10000*(p+1)+i*5
                r=row(f"{p}-{i}",t,account=f"account-{i%40}",
                      flags=("1","1","1") if fraud else ("0","0","0"),
                      label=str(int(fraud)))
                r[5]="999999" if fraud else "1500"
                records.append(r)
        report=evaluate(parse(raw(records)),(20000,30000,40000))
        self.assertEqual([p["scored"] for p in report["partitions"]],[360]*3)
        self.assertEqual(report["account_overlap"]["test_vs_train"],40)
        self.assertEqual(report["baseline_test"]["tp"],60)
        self.assertEqual(report["gate"],"NO_CANDIDATE") # perfect baseline cannot improve
        self.assertIsNone(report["chosen_test"])

if __name__=="__main__": unittest.main()
