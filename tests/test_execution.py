from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from quantlab.execution import Ledger, Settings, simulate, research, tape
from quantlab.platform import Store


class ExecutionTests(unittest.TestCase):
    def test_fifo_lots_and_fees(self):
        ledger=Ledger(100)
        ledger.fill("B",100,3);ledger.fill("B",110,2)
        ledger.fill("S",120,4)
        self.assertEqual(ledger.inventory,1)
        realized,unrealized,equity=ledger.mark(240)
        self.assertAlmostEqual(realized,61.1)
        self.assertAlmostEqual(unrealized,8.9)
        self.assertAlmostEqual(equity,70)
        with self.assertRaises(ValueError):ledger.fill("S",120,2)

    def test_no_future_observations_and_virtual_delays(self):
        c=Settings()
        s,orders,fills,path,obs=simulate(c)
        for r in orders:
            self.assertEqual(r[3]-r[2],c.feed_delay_ms)
            self.assertEqual(r[4]-r[3],c.order_delay_ms)
            self.assertLess(r[4],c.steps)
            self.assertEqual(r[6],r[7]+r[8])
        self.assertTrue(all(r[2]-r[1]==c.feed_delay_ms for r in obs))
        self.assertEqual(len(path),c.steps)

    def test_inventory_and_cash_reconciliation(self):
        c=Settings(max_inventory=35,order_delay_ms=5)
        s,orders,fills,path,_=simulate(c)
        cash=inventory=0.
        for r in fills:
            direction=1 if r[4]=="B" else -1
            inventory+=direction*r[6]
            cash-=direction*r[5]*r[6]+r[7]
            self.assertTrue(0<=inventory<=c.max_inventory)
        self.assertEqual(inventory,s["final_inventory"])
        self.assertAlmostEqual(cash,path[-1][5],places=6)
        for r in path:
            self.assertAlmostEqual(r[6]+r[7],r[8],places=7)
            self.assertAlmostEqual(r[5]+r[4]*r[2],r[8],places=7)
        self.assertGreater(sum(r[8] for r in orders),0)

    def test_fee_sensitivity_same_fills(self):
        c=Settings(fee_bps=0)
        zero,_,f0,_,_=simulate(c)
        charged,_,f1,_,_=simulate(replace(c,fee_bps=5))
        self.assertEqual([r[:7] for r in f0],[r[:7] for r in f1])
        self.assertAlmostEqual(zero["equity_pnl_ticks"]-charged["equity_pnl_ticks"],charged["total_fees_ticks"],places=6)

    def test_determinism_and_prefix(self):
        c=Settings(steps=200)
        self.assertEqual(simulate(c),simulate(c))
        self.assertEqual(list(tape(c)),list(tape(replace(c,steps=400)))[:200])
        short=simulate(c);long=simulate(replace(c,steps=400))
        self.assertEqual([r for r in short[2] if r[1]<190],[r for r in long[2] if r[1]<190])
        self.assertEqual(short[3][:190],long[3][:190])

    def test_slippage_decomposition(self):
        for delay in (0,2,5,15):
            s,orders,fills,_,_=simulate(Settings(order_delay_ms=delay))
            self.assertEqual(s["filled_units"],sum(f[6] for f in fills))
            self.assertEqual(s["slippage_decomposition_units"],s["filled_units"])
            self.assertAlmostEqual(s["mean_signed_slippage_ticks"],s["mean_latency_movement_ticks"]+s["mean_liquidity_cost_ticks"],places=10)
            self.assertGreaterEqual(s["max_inventory_observed"],s["final_inventory"])

    def test_same_time_and_pending(self):
        c=Settings(feed_delay_ms=0,order_delay_ms=0,observation_interval=1)
        s,orders,_,_,obs=simulate(c)
        self.assertGreater(s["orders"],0)
        self.assertTrue(all(r[2]==r[3]==r[4] for r in orders))
        self.assertFalse(any(r[6] for r in obs))
        delayed=simulate(replace(c,order_delay_ms=10))
        self.assertTrue(any(r[7]=="pending" for r in delayed[-1]))
        for a,b in zip(delayed[1],delayed[1][1:]):
            self.assertLessEqual(a[4],b[3])

    def test_invalid_settings(self):
        for kw in ({"steps":0},{"fee_bps":-1},{"order_delay_ms":True},{"max_inventory":0}):
            with self.assertRaises(ValueError):Settings(**kw)

    def test_profile_and_artifacts(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);store=Store(root)
            rid=store.create({"profile":"execution"})
            result=store.execute(rid)
            self.assertEqual(result["status"],"succeeded",result.get("error"))
            row=store.detail(rid)
            self.assertEqual(len(row["results"]["charts"]["execution"]),1200)
            self.assertEqual(len(row["results"]["summaries"]["execution"]["scenarios"]),3)
            for name in ("market_tape.csv","noise_orders.csv","orders.csv","fills.csv","equity.csv","observations.csv"):
                self.assertIsNotNone(store.artifact(rid,"execution",name))


if __name__=="__main__": unittest.main()
