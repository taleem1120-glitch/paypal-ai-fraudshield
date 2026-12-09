from itertools import product
import unittest
from risk_intelligence import Scenario, explain


class RuleBoundaryTests(unittest.TestCase):
    def test_all_indicator_combinations_and_amount_boundary(self):
        for a in ("0","999.99","1000","1000.01","999999999.99"):
            for flags in product((False,True),repeat=3):
                with self.subTest(amount=a,flags=flags):
                    score=explain(Scenario("test",a,*flags))
                    expected=(25 if float(a)>1000 else 0)+sum(w for w,f in zip((30,20,25),flags) if f)
                    self.assertEqual(score["rule_score"],expected)
                    self.assertEqual(score["risk_band"],"high" if expected>=60 else "medium" if expected>=30 else "low_indicated")
                    self.assertEqual(len(score["reason_codes"]),sum(flags)+(float(a)>1000))
    def test_flag_monotonicity(self):
        for flags in product((False,True),repeat=3):
            old=explain(Scenario("test","10",*flags))["rule_score"]
            for i,w in enumerate((30,20,25)):
                if not flags[i]:
                    changed=list(flags);changed[i]=True
                    self.assertEqual(explain(Scenario("test","10",*changed))["rule_score"],old+w)
    def test_ambiguous_indicators_rejected(self):
        for value in (None,0,1,"false","true",[],{},2):
            for i in range(3):
                flags=[False]*3;flags[i]=value
                with self.subTest(value=value,index=i):
                    with self.assertRaises(ValueError):
                        explain(Scenario("test","10",*flags))
    def test_invalid_amount(self):
        for amount in ("NaN","Infinity","-0.01","1000000000.01","invalid"):
            with self.subTest(amount=amount):
                with self.assertRaises(ValueError):
                    explain(Scenario("test",amount))


if __name__=="__main__":
    unittest.main()
