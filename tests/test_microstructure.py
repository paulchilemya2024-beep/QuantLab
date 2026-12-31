import unittest
import tempfile
from pathlib import Path
from quantlab.microstructure import Book, Event, fixture, replay
from quantlab.platform import Store


def limit(i,s,p,q):return Event("ADD",i,s,p,q)


class OrderBookTests(unittest.TestCase):
    def test_price_time_priority_and_partial_fill(self):
        b=Book()
        for e in (limit(1,"S",101,5),limit(2,"S",100,3),limit(3,"S",100,6)):b.process(e)
        fills,s=b.process(limit(4,"B",101,7))
        self.assertEqual(fills,[(4,4,2,100,3),(4,4,3,100,4)])
        self.assertEqual(s[8:10],(100,2))
        fills,_=b.process(Event("MARKET",5,"B",0,5))
        self.assertEqual(fills,[(5,5,3,100,2),(5,5,1,101,3)])

    def test_market_remainder_does_not_rest(self):
        b=Book();b.process(limit(1,"B",99,3))
        f,s=b.process(Event("MARKET",2,"S",0,5))
        self.assertEqual(f,[(2,2,1,99,3)])
        self.assertEqual(s[3:6],(3,2,0));self.assertFalse(b.active)

    def test_limit_remaining_rests(self):
        b=Book();b.process(limit(1,"S",100,4))
        f,s=b.process(limit(2,"B",101,9))
        self.assertEqual(s[3:8],(4,0,5,101,5))
        self.assertEqual(b.active[2],("B",101))

    def test_cancel_middle_order_and_no_id_reuse(self):
        b=Book()
        for i in (1,2,3):b.process(limit(i,"B",100,2))
        b.process(Event("CANCEL",2,"-",0,0))
        with self.assertRaises(ValueError):b.process(limit(2,"B",99,2))
        with self.assertRaises(ValueError):b.process(Event("CANCEL",2,"-",0,0))
        fills,_=b.process(Event("MARKET",4,"S",0,4))
        self.assertEqual([f[2] for f in fills],[1,3])

    def test_invariants_on_random_stream(self):
        b=Book()
        for e in fixture(4000,123):
            f,s=b.process(e)
            if e.event!="CANCEL":self.assertEqual(sum(s[3:6]),e.quantity)
            self.assertEqual(sum(t[4] for t in f),s[3])
            if s[6] and s[8]:self.assertGreater(s[8],s[6])
            for side in ("B","S"):
                self.assertEqual(b.totals[side],{p:sum(level.values()) for p,level in b.levels[side].items()})
            self.assertEqual(set(b.active),{oid for side in b.levels.values() for level in side.values() for oid in level})

    def test_invalid_rows(self):
        for args in (("ADD",0,"B",1,1),("ADD",1,"B",0,1),("MARKET",1,"B",2,1),("CANCEL",1,"S",0,0)):
            with self.assertRaises(ValueError):Event(*args)

    def test_determinism_and_platform_integration(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"a";c=Path(d)/"b"
            replay(fixture(100),a);replay(fixture(100),c)
            self.assertEqual((a/"fills.csv").read_bytes(),(c/"fills.csv").read_bytes())
            store=Store(Path(d)/"platform")
            rid=store.create({"profile":"microstructure"});row=store.execute(rid)
            self.assertEqual(row["status"],"succeeded",row.get("error"))
            detail=store.detail(rid)
            self.assertEqual(len(detail["results"]["charts"]["microstructure"]),2000)
            self.assertIsNotNone(store.artifact(rid,"microstructure","fills.csv"))


if __name__=="__main__":unittest.main()
