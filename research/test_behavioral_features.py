import unittest
from dataclasses import replace
from research.behavioral_features import Event, extract, DAY

def event(tx, t, *, account="a", tenant="one", device="d1", cents=1000, observed=None):
    return Event(tenant,account,tx,t,t if observed is None else observed,cents,device)

class BehavioralTests(unittest.TestCase):
    def test_cold_start(self):
        self.assertEqual(extract([event("1",100)])[0],(0,0,0,0.,0.,0,0,1))
    def test_windows_and_novel_device(self):
        rows=[event("1",100),event("2",700),event("3",DAY+700,device="d2",cents=2000)]
        a,b,c=extract(rows)
        self.assertEqual(b[:3],(1,1,1))
        self.assertEqual(c[:3],(0,1,2))
        self.assertEqual(c[5],1)
        self.assertGreater(c[3],0)
    def test_equal_decision_time_isolated(self):
        rows=[event("1",100,observed=200),event("2",150,observed=200)]
        self.assertEqual(extract(rows)[1][7],1)
        self.assertEqual(extract(rows+[event("3",250)])[2][2],2)
    def test_late_arrival_no_future_occurrence(self):
        rows=[event("1",200),event("2",100,observed=300),event("3",400)]
        self.assertEqual(extract(rows)[1][2],0)
        self.assertEqual(extract(rows)[2][2],2)
    def test_prefix_invariance(self):
        rows=[event(str(i),100*i,device="d"+str(i%2)) for i in range(1,30)]
        full=extract(rows)
        for n in range(1,len(rows)+1):
            self.assertEqual(extract(rows[:n]),full[:n])
    def test_tenant_and_account_isolation(self):
        rows=[event("1",100),event("1",200,tenant="two"),event("2",300,account="b")]
        self.assertTrue(all(x[7]==1 for x in extract(rows)))
    def test_unknown_device(self):
        rows=[event("1",100,device=None),event("2",200),event("3",300,device=None)]
        a,b,c=extract(rows)
        self.assertEqual((a[5],a[6],b[5],c[5],c[6]),(0,1,0,0,1))
    def test_30_day_boundary(self):
        rows=[event("1",100),event("2",100+30*DAY),event("3",101+30*DAY)]
        self.assertEqual([v[2] for v in extract(rows)],[0,1,1])
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError): extract([event("1",100),event("1",200)])
    def test_order_rejected(self):
        with self.assertRaises(ValueError): extract([event("1",200),event("2",100)])
    def test_invalid_inputs(self):
        e=event("1",100)
        for v in (replace(e,amount_cents=True),replace(e,amount_cents=-1),
                  replace(e,observed=99),replace(e,tenant=""),replace(e,device="bad token"),
                  replace(e,occurred=True),replace(e,amount_cents=100_000_000_001)):
            with self.subTest(v=v),self.assertRaises(ValueError): extract([v])
    def test_bounded_history(self):
        rows=[event(str(i),i) for i in range(4098)]
        with self.assertRaisesRegex(ValueError,"history limit"): extract(rows)

if __name__=="__main__": unittest.main()
