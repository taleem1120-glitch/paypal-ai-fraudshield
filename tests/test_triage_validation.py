import unittest,json
from uuid import UUID
from enterprise_core.triage_validation import evaluate
class TriageValidationTests(unittest.TestCase):
    def row(self,n,label,day,flags=(True,True,True),currency="USD"):
        return {"id":str(UUID(int=n)),"observed_at":f"2026-02-{day:02}T00:00:00Z","label":label,
                "transaction":{"amount":"2000","currency":currency,"country_mismatch":flags[0],"new_account":flags[1],"unusual_activity":flags[2]}}
    def raw(self,rows):return "\n".join(map(json.dumps,rows)).encode()
    def run_eval(self,v,h,**kwargs):
        return evaluate(self.raw(v),self.raw(h),"2026-01-01T00:00:00Z",provenance="synthetic",**kwargs)
    def test_separate_threshold_and_holdout_errors(self):
        v=[self.row(1,True,1),self.row(2,False,1,(False,False,False))]
        h=[self.row(3,False,2),self.row(4,True,2,(False,False,False)),self.row(5,True,2,currency="IQD")]
        r=self.run_eval(v,h,max_fpr=0,max_alert_fraction=.5)
        self.assertEqual(r["threshold"],100)
        m=r["holdout"]["overall"]
        self.assertEqual(m["candidate"]["fp"],1)
        self.assertEqual(m["fraud_outside_alert_and_review"],1)
        self.assertEqual(m["review_only_fraud"],1)
        self.assertEqual(m["workload"], {"alert_rows": 1, "manual_only_rows": 1,
                         "total_queued": 2, "fraction_queued": 2/3, "legitimate_queued": 1})
        self.assertFalse(r["production_policy_changed"])
    def test_tie_abstains_from_alert(self):
        v=[self.row(1,True,1),self.row(2,False,1)]
        r=self.run_eval(v,[self.row(3,True,2)],max_fpr=0,max_alert_fraction=.5)
        self.assertIsNone(r["threshold"])
        self.assertEqual(r["holdout"]["overall"]["candidate"]["tp"],0)
        self.assertEqual(r["holdout"]["overall"]["review_only_fraud"],1)
    def test_reject_leakage(self):
        v=[self.row(1,True,1),self.row(2,False,1)]
        for h in [[self.row(1,True,2)],[self.row(3,True,1)]]:
            with self.assertRaises(ValueError):self.run_eval(v,h)

    def test_monitoring_detects_shift_and_budget_breach(self):
        v=[self.row(1,True,1),self.row(2,False,1,(False,False,False))]
        h=[self.row(3,False,2),self.row(4,True,2)]
        r=self.run_eval(v,h,max_fpr=0,max_alert_fraction=.5)["monitoring"]
        self.assertAlmostEqual(r["score_total_variation"],.5)
        self.assertTrue(r["current_fpr_budget_exceeded"])
        self.assertTrue(r["current_alert_capacity_exceeded"])
        self.assertFalse(r["automatic_policy_change"])

    def test_monitoring_no_usd_is_not_zero_drift(self):
        v=[self.row(1,True,1),self.row(2,False,1,(False,False,False))]
        r=self.run_eval(v,[self.row(3,True,2,currency="IQD")],max_fpr=0,max_alert_fraction=.5)["monitoring"]
        self.assertIsNone(r["score_total_variation"])
        self.assertIsNone(r["current_fpr_budget_exceeded"])

    def test_abstentions_cannot_dilute_threshold_false_positive_rate(self):
        validation = [self.row(1, True, 1), self.row(2, False, 1)]
        validation.extend(self.row(i, False, 1, (None, False, False)) for i in range(3, 12))
        holdout = [self.row(12, True, 2), self.row(13, False, 2)]
        result = self.run_eval(validation, holdout, max_fpr=.1, max_alert_fraction=1)
        self.assertIsNone(result["threshold"])

    def test_no_scored_legitimate_validation_abstains(self):
        validation = [self.row(1, True, 1), self.row(2, False, 1, (None, False, False))]
        result = self.run_eval(validation, [self.row(3, False, 2)], max_alert_fraction=1)
        self.assertIsNone(result["threshold"])

    def test_staff_capacity_counts_manual_cases_across_currencies(self):
        validation = [self.row(1, True, 1), self.row(2, False, 1)]
        holdout = [self.row(3, True, 2, currency="IQD"), self.row(4, False, 2)]
        for limit, exceeded in ((None, None), (0, True), (.5, True), (1, False)):
            with self.subTest(limit=limit):
                result = self.run_eval(validation, holdout, max_queue_fraction=limit)
                monitor = result["monitoring"]
                self.assertFalse(monitor["current_alert_capacity_exceeded"])
                self.assertIs(monitor["all_currency_queue_capacity_exceeded"], exceeded)
                self.assertEqual(result["holdout"]["overall"]["workload"]["total_queued"], 2)

    def test_invalid_staff_capacity_is_rejected(self):
        for invalid in (-.1, 1.1, float("nan"), float("inf")):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "Queue fraction"):
                self.run_eval([], [], max_queue_fraction=invalid)
