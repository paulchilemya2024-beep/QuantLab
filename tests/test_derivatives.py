import json
import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from quantlab.derivatives import Contract, black_scholes, bounds, binomial, monte_carlo, implied_volatility
from quantlab.platform import Store


class DerivativesTests(unittest.TestCase):
    def setUp(self):
        self.c=Contract()

    def test_reference_values(self):
        self.assertAlmostEqual(black_scholes(self.c,"call")["price"],10.4505835722,places=8)
        self.assertAlmostEqual(black_scholes(self.c,"put")["price"],5.5735260223,places=8)

    def test_parity_and_bounds_with_dividends(self):
        for c in (self.c, replace(self.c,dividend=.03,strike=110),
                  replace(self.c,rate=-.02,volatility=.4,maturity=.5)):
            call=black_scholes(c,"call")["price"]
            put=black_scholes(c,"put")["price"]
            self.assertAlmostEqual(call-put,c.spot*math.exp(-c.dividend*c.maturity)-c.strike*math.exp(-c.rate*c.maturity),places=10)
            for kind,price in (("call",call),("put",put)):
                lo,hi=bounds(c,kind)
                self.assertTrue(lo<=price<=hi)

    def test_analytic_greeks(self):
        c=replace(self.c,dividend=.02)
        for kind in ("call","put"):
            result=black_scholes(c,kind)
            def price(**kw): return black_scholes(replace(c,**kw),kind)["price"]
            h=.01
            self.assertAlmostEqual(result["delta"],(price(spot=c.spot+h)-price(spot=c.spot-h))/(2*h),places=6)
            self.assertAlmostEqual(result["gamma"],(price(spot=c.spot+h)-2*result["price"]+price(spot=c.spot-h))/h**2,places=7)
            h=1e-5
            self.assertAlmostEqual(result["vega_1pp"],(price(volatility=c.volatility+h)-price(volatility=c.volatility-h))/(200*h),places=6)
            self.assertAlmostEqual(result["rho_1pp"],(price(rate=c.rate+h)-price(rate=c.rate-h))/(200*h),places=6)
            self.assertAlmostEqual(result["theta_year"],-(price(maturity=c.maturity+h)-price(maturity=c.maturity-h))/(2*h),places=6)

    def test_implied_volatility_roundtrip(self):
        for sigma in (.1,.2,.55,1.0):
            for kind in ("call","put"):
                c=replace(self.c,volatility=sigma,dividend=.02)
                price=black_scholes(c,kind)["price"]
                self.assertAlmostEqual(implied_volatility(self.c if c.dividend==0 else replace(self.c,dividend=.02),kind,price),sigma,places=7)

    def test_tree_convergence(self):
        for kind in ("call","put"):
            exact=black_scholes(self.c,kind)["price"]
            e50=abs(binomial(self.c,kind,50)-exact)
            e800=abs(binomial(self.c,kind,800)-exact)
            self.assertLess(e800,e50)
            self.assertLess(e800,.005)

    def test_american_exercise(self):
        c=self.c
        self.assertAlmostEqual(binomial(c,"call",400,True),binomial(c,"call",400),places=9)
        self.assertGreater(binomial(c,"put",400,True),binomial(c,"put",400))
        self.assertGreaterEqual(binomial(replace(c,spot=65),"put",200,True),35)

    def test_monte_carlo(self):
        for kind in ("call","put"):
            res=monte_carlo(self.c,kind,20000,42)
            self.assertEqual(res,monte_carlo(self.c,kind,20000,42))
            self.assertEqual(res["paths"],40000)
            self.assertGreater(res["standard_error"],0)
            self.assertLess(abs(res["price"]-black_scholes(self.c,kind)["price"]),4*res["standard_error"])
            self.assertLess(res["standard_error"],monte_carlo(self.c,kind,500,42)["standard_error"])

    def test_invalid_inputs(self):
        for kw in ({"spot":0},{"volatility":float("nan")},{"rate":True},{"maturity":0}):
            with self.assertRaises(ValueError): Contract(**kw)
        for price in (0,100,float("nan")):
            with self.assertRaises(ValueError): implied_volatility(self.c,"call",price)
        with self.assertRaises(ValueError): black_scholes(self.c,"other")
        with self.assertRaises(ValueError): binomial(replace(self.c,rate=1,volatility=.01),"call",1)
        with self.assertRaises(ValueError): monte_carlo(self.c,"put",1)

    def test_platform_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder))
            rid=store.create({"profile":"derivatives"})
            result=store.execute(rid)
            self.assertEqual(result["status"],"succeeded",result.get("error"))
            row=store.detail(rid)
            self.assertEqual(len(row["results"]["charts"]["derivatives"]),42)
            self.assertEqual(len(row["results"]["charts"]["derivatives_convergence"]),18)
            self.assertAlmostEqual(row["results"]["summaries"]["derivatives"]["models"]["call"]["black_scholes"]["price"],10.4505835722,places=8)
            self.assertIsNotNone(store.artifact(rid,"derivatives","spot_sensitivity.csv"))


if __name__=="__main__": unittest.main()
