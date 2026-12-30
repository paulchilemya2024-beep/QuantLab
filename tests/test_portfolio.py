import math
import unittest
from copy import deepcopy
from quantlab.portfolio import (ASSETS, STRATEGIES, load_data, moments, allocations,
                                variance, optimize, tail_risk, risk_estimate, walk_forward)


class PortfolioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, cls.quality = load_data()

    def test_real_sample(self):
        self.assertEqual(cls_count := self.quality['input_dates'],521)
        self.assertEqual(len(self.records),cls_count-20)
        self.assertAlmostEqual(self.records[0]['AUD_USD_return'],.6562/.6591-1)

    def test_grid_constraints(self):
        grid=allocations(3,5)
        self.assertEqual(len(grid),231)
        self.assertEqual(len(set(grid)),231)
        for w in grid:
            self.assertAlmostEqual(sum(w),1)
            self.assertTrue(all(v>=0 for v in w))
        self.assertIn((1,0,0),grid)
        self.assertIn((0,0,1),grid)

    def test_covariance_and_portfolio_variance(self):
        mu,cov=moments([(-.01,.01),(0,0),(.01,-.01)])
        self.assertEqual(mu,(0,0))
        self.assertAlmostEqual(cov[0][1],-.0001)
        self.assertAlmostEqual(variance((.5,.5),cov),0)

    def test_optimization_and_frontier(self):
        cov=((.01,0),(0,.01))
        low,utility,frontier=optimize((.01,.02),cov,allocations(2,5),gamma=10)
        self.assertEqual(low,(.5,.5))
        self.assertGreater(utility[1],.5)
        self.assertTrue(all(a['expected_return_252']<b['expected_return_252'] and a['variance_252']<=b['variance_252'] for a,b in zip(frontier,frontier[1:])))

    def test_tail_risk_fractional(self):
        result=tail_risk([1,2,3,4,5],.7)
        self.assertEqual(result['var'],4)
        self.assertAlmostEqual(result['expected_shortfall'],(5+.5*4)/1.5)
        self.assertGreaterEqual(result['expected_shortfall'],result['var'])

    def test_monte_carlo_reproducibility(self):
        returns=[(-.01,.01),(0,0),(.01,-.01)]
        mu,cov=moments(returns)
        a=risk_estimate((.25,.75),returns,mu,cov,scenarios=1000,seed=5)
        self.assertEqual(a,risk_estimate((.25,.75),returns,mu,cov,scenarios=1000,seed=5))
        self.assertGreaterEqual(a['normal_monte_carlo']['expected_shortfall'],a['normal_monte_carlo']['var'])

    def test_temporal_boundary_cost_and_drift(self):
        result=walk_forward(self.records[:80],window=30,rebalance=5,scenarios=100)
        for a in result['audit']:
            self.assertLess(a['last_training_end'],a['as_of'])
        p=result['paths']['equal_weight']
        self.assertEqual(p[0]['turnover'],1)
        self.assertAlmostEqual(p[0]['cost_fraction'],.001)
        self.assertAlmostEqual(p[0]['equity'],(1-.001)*(1+p[0]['gross_return']))
        self.assertFalse(p[1]['rebalanced'])
        self.assertEqual(p[1]['turnover'],0)
        previous=self.records[31]
        for a in ASSETS:
            self.assertAlmostEqual(p[1][f'weight_{a}'],(1/3)*(1+previous[f'{a}_return'])/(1+p[0]['gross_return']))
        for k in STRATEGIES:
            rows=result['paths'][k]
            self.assertEqual(len(rows),49)
            for row in rows:
                self.assertAlmostEqual(sum(row[f'weight_{a}'] for a in ASSETS),1)
        self.assertEqual(len(result['risk_rows']),len(result['audit'])*3)

    def test_future_data_does_not_change_prior_weights(self):
        records=deepcopy(self.records[:80])
        a=walk_forward(records,window=30,rebalance=5,scenarios=100)
        records[31]['EUR_USD_return'] += .1
        b=walk_forward(records,window=30,rebalance=5,scenarios=100)
        self.assertEqual(a['audit'][0],b['audit'][0])
        self.assertNotEqual(a['paths']['equal_weight'][0]['gross_return'],b['paths']['equal_weight'][0]['gross_return'])

    def test_reject_gap_and_invalid_cost(self):
        with self.assertRaises(ValueError):
            walk_forward(self.records[:50]+self.records[51:60],window=30,scenarios=100)
        with self.assertRaises(ValueError):
            walk_forward(self.records[:60],window=30,cost_bps=-5,scenarios=100)


if __name__=='__main__':
    unittest.main()
