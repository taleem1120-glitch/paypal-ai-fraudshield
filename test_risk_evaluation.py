import csv
import io
import unittest
from risk_evaluation import FIELDS, evaluate, load, average_precision, wilson

CUTOFF = "2026-02-01T00:00:00Z"
ASOF = "2026-04-01T00:00:00Z"


def row(ident, month, label, amount="10", flags=("0","0","0"), currency="USD"):
    t = f"2026-{month:02d}-01T00:00:00Z"
    return [ident,t,t,t,amount,currency,*flags,str(label)]


def csv_bytes(rows):
    s=io.StringIO()
    w=csv.writer(s)
    w.writerow(FIELDS)
    w.writerows(rows)
    return s.getvalue().encode()


def fixture():
    return [row(f"{m}-{i}",m,y,a,f) for m in (1,2) for i,(y,a,f) in enumerate([
        (1,"1500",("1","1","1")), (1,"20",("1","1","1")),
        (0,"1500",("0","0","0")), (0,"20",("0","0","0")),
        (1,"20",("","1","1")), (0,"20",("0","","0"))])]


class EvaluationTests(unittest.TestCase):
    def test_known_counts_and_abstention(self):
        out=evaluate(csv_bytes(fixture()),CUTOFF,ASOF,min_recall=.6,min_per_class=1)
        m=out["holdout_fixed_rule"]
        self.assertEqual((m["tp"],m["fp"],m["fn"],m["tn"],m["abstained"]),(2,0,0,2,2))
        self.assertAlmostEqual(m["recall_all_including_abstentions"],2/3)
        self.assertEqual(m["average_precision_scored"],1.)
        self.assertEqual(out["holdout_amount_only_common_support"]["scored"],4)
        self.assertEqual(out["holdout_amount_only_all_usd"]["scored"],6)
        self.assertIsNotNone(out["selected_threshold"])

    def test_calibration_does_not_look_at_holdout(self):
        rows=fixture()
        first=evaluate(csv_bytes(rows),CUTOFF,ASOF,.6,1)
        for r in rows[6:]:
            r[-1]=str(1-int(r[-1]))
        second=evaluate(csv_bytes(rows),CUTOFF,ASOF,.6,1)
        self.assertEqual(first["selected_threshold"],second["selected_threshold"])
        self.assertNotEqual(first["holdout_fixed_rule"],second["holdout_fixed_rule"])

    def test_unreachable_recall_abstains_from_selection(self):
        out=evaluate(csv_bytes(fixture()),CUTOFF,ASOF,.9,1)
        self.assertIsNone(out["selected_threshold"])
        self.assertIsNone(out["holdout_calibrated_rule"])

    def test_late_label_excluded(self):
        rows=fixture()
        extra=row("late",1,1,flags=("1","1","1"))
        extra[3]="2026-03-01T00:00:00Z"
        out=evaluate(csv_bytes(rows+[extra]),CUTOFF,ASOF,.6,1)
        self.assertEqual(out["excluded_late_or_future_labels"],1)

    def test_invalid_schema_and_rows(self):
        for column,value in [(2,"2026-05-01T00:00:00Z"),(1,"2026-01-01"),(4,"NaN"),(4,"1.234"),(6,"true"),(9,"unknown"),(0,"a b")]:
            with self.subTest(column=column,value=value):
                r=row("x",1,1); r[column]=value
                with self.assertRaises(ValueError): load(csv_bytes([r]))
        with self.assertRaises(ValueError): load(csv_bytes([row("x",1,1),row("x",2,0)]))
        with self.assertRaises(ValueError): load(b"wrong,header\n1,2\n")

    def test_non_usd_abstains_from_both(self):
        self.assertEqual(load(csv_bytes([row("x",1,1,currency="EUR")]))[0][3:],(None,None))

    def test_small_samples_fail_closed(self):
        with self.assertRaisesRegex(ValueError,"insufficient"):
            evaluate(csv_bytes(fixture()),CUTOFF,ASOF)

    def test_ties_and_undefined_metrics(self):
        self.assertEqual(average_precision([(1,25),(0,25)]),.5)
        self.assertIsNone(average_precision([(1,25)]))
        self.assertIsNone(wilson(0,0))
        lo,hi=wilson(2,2)
        self.assertLess(lo,1.)
        self.assertAlmostEqual(hi,1.)


if __name__=="__main__":
    unittest.main()
