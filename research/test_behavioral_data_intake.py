import csv
import io
import unittest
from hashlib import sha256
from research.behavioral_data_intake import HEADER, parse, cohorts

def token(s): return sha256(s.encode()).hexdigest()
def row(tx,t,*,tenant="t",account="a",device="d",flags=("0","0","0"),label="1",available=None):
    return [token(tenant),token(account),token(tx),str(t),str(t),"1000",token(device) if device else "",
            *flags,label,str(t+1 if available is None else available) if label else ""]
def raw(rows,header=HEADER):
    s=io.StringIO(newline="");w=csv.writer(s);w.writerow(header);w.writerows(rows)
    return s.getvalue().encode()

class IntakeTests(unittest.TestCase):
    def test_mature_cohorts(self):
        rows=parse(raw([row("a",10),row("b",20,available=45),row("c",35,label=""),
                        row("d",40,flags=("","1","0")),row("e",60)]))
        features,c=cohorts(rows,(30,50,70))
        self.assertEqual([v["mature"] for v in c],[[0],[3],[4]])
        self.assertEqual([v["scored"] for v in c],[[0],[],[4]])
        self.assertEqual(features[-1][2],4)
    def test_unknown_labels_not_negative(self):
        a=parse(raw([row("a",10,label="")]))
        self.assertIsNone(a[0].label)
        self.assertEqual(cohorts(a,(20,30,40))[1][0]["mature"],[])
    def test_label_changes_do_not_change_features(self):
        a=[row("a",10,label="0"),row("b",20,label="1")]
        b=[row("a",10,label="1"),row("b",20,label="0")]
        self.assertEqual(cohorts(parse(raw(a)),(30,40,50))[0],cohorts(parse(raw(b)),(30,40,50))[0])
    def test_reject_raw_identifiers(self):
        r=row("a",10);r[1]="name@example.com"
        with self.assertRaisesRegex(ValueError,"row 2") as e: parse(raw([r]))
        self.assertNotIn("example",str(e.exception))
    def test_reject_noncanonical_numbers(self):
        for value in ("-1","1.5","01","1e2","100000000001"):
            r=row("a",10);r[5]=value
            with self.subTest(value=value),self.assertRaises(ValueError): parse(raw([r]))
    def test_missing_or_early_label_time(self):
        for value in ("","9"):
            r=row("a",10);r[11]=value
            with self.assertRaises(ValueError): parse(raw([r]))
        r=row("a",10,label="");r[11]="12"
        with self.assertRaises(ValueError): parse(raw([r]))
    def test_reject_ambiguous_flags(self):
        with self.assertRaises(ValueError): parse(raw([row("a",10,flags=("false","1","0"))]))
    def test_duplicate_and_unordered_rejected(self):
        for rows in ([row("a",10),row("a",20)],[row("a",20),row("b",10)]):
            with self.assertRaises(ValueError): parse(raw(rows))
    def test_separate_tenants(self):
        a=parse(raw([row("a",10),row("a",20,tenant="other")]))
        self.assertEqual([x[7] for x in cohorts(a,(30,40,50))[0]],[1,1])
    def test_unknown_device_retained(self):
        a=parse(raw([row("a",10,device="")]))
        self.assertIsNone(a[0].event.device)
    def test_invalid_schema(self):
        for data in (raw([],HEADER+("name",)),raw([]),raw([row("a",10)+["x"]])):
            with self.assertRaises(ValueError): parse(data)
    def test_reject_future_and_bad_cutoffs(self):
        a=parse(raw([row("a",50)]))
        for cuts in ((20,30,40),(60,60,70),(20,30,50),(True,60,70)):
            with self.assertRaises(ValueError): cohorts(a,cuts)

if __name__=="__main__": unittest.main()
