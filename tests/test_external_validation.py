import unittest
from scripts.evaluate_external_validation import workflow,buyer,judge,read_rows,TEMPLATES,METRICS,CRITERIA

def pair(i, failure=False, improvement=True):
    rows=[]
    for name,t in (("baseline",100),("fex",70 if improvement else 105)):
        row={"participant_code":str(i),"comparator":"manual-test-fixture","case_pack":"A" if (name=="baseline")==(i%4<2) else "B",
             "sequence":"AB" if i%2==0 else "BA","workflow":name,"tool_revision":"fixture-"+name,
             "elapsed_seconds":str(t),"timeout_seconds":"120","interruption_reason":"","exclusion_reason":""}
        row.update({k:"1" for k in METRICS})
        if failure and name=="fex":
            row["completed"]="0";row["original_digest_match"]="0"
        rows.append(row)
    return rows

class EvaluationTests(unittest.TestCase):
    def test_empty_templates_never_pass(self):
        for kind,fn in (("workflow-study",workflow),("buyer-study",buyer),("mock-judge",judge)):
            self.assertEqual(fn(read_rows(TEMPLATES/(kind+"-template.csv"),kind))["status"],"NO_OBSERVATIONS")
    def test_paired_fixture_passes(self):
        r=workflow([x for i in range(20) for x in pair(i)])["comparators"][0]
        self.assertEqual(r["gate"],"PASS_PILOT")
        self.assertAlmostEqual(r["median_paired_time_reduction_percent"],30)
    def test_case_pack_confounding_blocks(self):
        rows=[x for i in range(20) for x in pair(i)]
        for row in rows:
            row["case_pack"]="A" if row["workflow"]=="baseline" else "B"
        result=workflow(rows)["comparators"][0]
        self.assertFalse(result["balanced_case_allocation"])
        self.assertEqual(result["gate"],"INSUFFICIENT_DESIGN")
    def test_failed_integrity_blocks(self):
        r=workflow([x for i in range(20) for x in pair(i,failure=i==0)])["comparators"][0]
        self.assertEqual(r["gate"],"FAIL_PILOT")
        self.assertEqual(r["fex_integrity_failures"],1)
    def test_small_sample_and_no_improvement(self):
        self.assertEqual(workflow(pair(0))["comparators"][0]["gate"],"INSUFFICIENT_DESIGN")
        self.assertEqual(workflow([x for i in range(20) for x in pair(i,improvement=False)])["comparators"][0]["gate"],"FAIL_PILOT")
    def test_missing_duplicate_excluded_or_mixed_pairs_rejected(self):
        for rows in (pair(0)[:1],pair(0)+pair(0),pair(0)+pair(1)):
            if len(rows)==4 and rows[0]["participant_code"]!=rows[2]["participant_code"]:
                rows[-1]["tool_revision"]="other"
            with self.assertRaises(ValueError): workflow(rows)
        rows=pair(0);rows[0]["exclusion_reason"]="bad outcome"
        with self.assertRaises(ValueError): workflow(rows)
    def test_buyer_intent_not_inferred(self):
        row={"prospect_code":"fixture","organization_type":"test","role":"test","current_workflow":"test","consent_reference":"fixture",
             "budget_authority":"1","pain_validated":"1","pilot_agreed":"1","pilot_completed":"0","written_intent":"1","price_range":"","currency":""}
        with self.assertRaises(ValueError): buyer([row])
        row["written_intent"]="0"
        self.assertEqual(buyer([row])["gate"],"TARGET_NOT_MET")
    def test_mock_score_requires_three_and_eligibility(self):
        rows=[]
        for i in range(3):
            r={"event":"fixture","submission_revision":"fixture","reviewer_code":str(i),"eligibility_pass":"1","evidence_references":"fixture"}
            r.update({k+"_1_to_5":"4" for k in CRITERIA});rows.append(r)
        self.assertIsNone(judge(rows[:2])["panels"][0]["mock_mean_out_of_25"])
        self.assertEqual(judge(rows)["panels"][0]["mock_mean_out_of_25"],20)
        rows[0]["eligibility_pass"]="0"
        self.assertIsNone(judge(rows)["panels"][0]["mock_mean_out_of_25"])
