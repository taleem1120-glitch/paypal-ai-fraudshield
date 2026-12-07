import unittest
import numpy as np
from research.behavioral_external_evaluation import metrics, choose, evaluate, paired_account_uncertainty, evidence_gate
from research.test_behavioral_data_intake import row, raw
from research.behavioral_data_intake import parse

class ExternalTests(unittest.TestCase):
    def test_abstention_counts_against_recall(self):
        r=metrics(np.array([1,1,0,0]),np.array([.9,.1,.8,.1]),.85,3,5)
        self.assertEqual(r["recall"],1/3)
        self.assertEqual(r["coverage"],.8)
        self.assertEqual(r["fraud_not_detected_total"],2)
        self.assertEqual(r["positive_coverage"],2/3)
        self.assertEqual(r["negative_coverage"],1.)
        self.assertEqual(r["abstained_fraud"],1)
        self.assertEqual(r["abstained_legitimate"],0)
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
    def test_abstained_negative_denominator_is_explicit(self):
        r=metrics(np.array([1,0]),np.array([.9,.9]),.8,1,4)
        self.assertEqual(r["fpr"],1.)
        self.assertEqual(r["fpr_all_mature"],1/3)
        self.assertEqual(r["negative_coverage"],1/3)
        self.assertEqual(r["abstained_legitimate"],2)

    def test_cluster_diagnostics_count_abstained_fraud_and_hide_tokens(self):
        records=[]
        for i in range(40):
            for label in (1,0):
                records.append(row(f"{i}-{label}",100+i*2+label,
                                   account=f"acct-{i}",label=str(label)))
        rows=parse(raw(records))
        mature=list(range(80))
        scored=list(range(0,80,2))+list(range(1,80,2))
        old=np.array([True]*20+[False]*20+[True]*10+[False]*30)
        new=np.array([True]*30+[False]*10+[False]*40)
        r=paired_account_uncertainty(rows,mature,scored,old,new,replicates=100)
        self.assertEqual(r["account_clusters"],40)
        self.assertGreaterEqual(r["valid_replicates"],95)
        self.assertGreater(r["recall_delta95"][0],0)
        self.assertLess(r["fpr_delta95"][1],0)
        self.assertEqual(r["candidate_precision95"],[1.,1.])
        self.assertEqual(set(r),{"account_clusters","valid_replicates","precision_delta95",
                                 "recall_delta95","fpr_delta95","candidate_precision95"})

    def test_evidence_screen_holds_weak_uncertainty(self):
        u={"candidate_precision95":[.96,1.],"precision_delta95":[.02,.1],
           "recall_delta95":[.01,.2],"fpr_delta95":[-.01,0.]}
        self.assertEqual(evidence_gate("PASS_DESCRIPTIVE",{"precision_wilson95":[.90,1.]},u),
                         "HOLD_UNCERTAINTY")
        self.assertEqual(evidence_gate("PASS_DESCRIPTIVE",{"precision_wilson95":[.96,1.]},u),
                         "PASS_INTERNAL_EVIDENCE_SCREEN")
        self.assertEqual(evidence_gate("PASS_DESCRIPTIVE",{},None),"HOLD_INSUFFICIENT_CLUSTER_EVIDENCE")
        self.assertEqual(evidence_gate("FAIL",None,None),"HOLD_POINT_METRICS")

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
        self.assertEqual(report["evidence_screen"],"HOLD_POINT_METRICS")

if __name__=="__main__": unittest.main()
