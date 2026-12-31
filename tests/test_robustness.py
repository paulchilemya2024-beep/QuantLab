from copy import deepcopy
import math
import unittest
from quantlab.robustness import (HOLDOUT, factor_fit, regime, ewma_vol, block_bootstrap,
                                execution_proxy, reprice, diagnostics, run)
from quantlab.portfolio import load_data, walk_forward, STRATEGIES


class RobustnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records,cls.quality=load_data(HOLDOUT)

    def test_distinct_period(self):
        self.assertEqual(self.quality['input_dates'],522)
        self.assertEqual(len(self.records),501)
        self.assertGreaterEqual(self.records[0]['start'],'2002-01-01')
        self.assertEqual(self.records[-1]['end'],'2003-12-31')

    def test_ols_and_constant_factor(self):
        a,b=factor_fit([3,5,7,9],[1,2,3,4])
        self.assertAlmostEqual(a,1); self.assertAlmostEqual(b,2)
        with self.assertRaises(ValueError): factor_fit([1,2,3],[1,1,1])

    def test_regime_prior_reference(self):
        low=[-.01,.01]*50
        loud=[-.05,.05]*10
        name,latest,ref=regime(low+loud)
        self.assertEqual(name,'high'); self.assertGreater(latest,ref)
        name,_,_=regime(loud*5+low[-20:])
        self.assertEqual(name,'low')

    def test_ewma(self):
        self.assertAlmostEqual(ewma_vol([.02]*20),.02)
        self.assertAlmostEqual(ewma_vol([.02]*20+[.1]),math.sqrt(.94*.02**2+.06*.1**2))

    def test_bootstrap_seed_and_constant(self):
        x=[.001]*30
        a=block_bootstrap(x,5,100,42)
        self.assertEqual(a,block_bootstrap(x,5,100,42))
        self.assertAlmostEqual(a['percentile_95_low'],.252)
        self.assertAlmostEqual(a['percentile_95_high'],.252)
        self.assertEqual(block_bootstrap([0]*30,5,100)['observed_annualized_mean_difference'],0)

    def test_cost_zero_and_sensitivity(self):
        self.assertEqual(execution_proxy(0,2),0)
        self.assertAlmostEqual(execution_proxy(.5,1,10,0),.0005)
        self.assertGreater(execution_proxy(.5,2),execution_proxy(.5,1))
        path=[{'turnover':1,'gross_return':.01},{'turnover':.1,'gross_return':-.01}]
        low=reprice(path,[1,1],10); high=reprice(path,[1,1],50)
        self.assertLess(high[-1]['equity'],low[-1]['equity'])
        self.assertEqual([r['turnover'] for r in low],[r['turnover'] for r in high])

    def test_no_future_regime_factor_or_risk(self):
        records=deepcopy(self.records[:150])
        a=walk_forward(records,window=120,scenarios=100)
        f,r,_=diagnostics(records,a)
        records[121]['EUR_USD_return']+=.1
        b=walk_forward(records,window=120,scenarios=100)
        g,s,_=diagnostics(records,b)
        for field in ('alpha_daily','beta','regime','last_training_end','vol_ratio'):
            self.assertEqual(f[0][field],g[0][field])
        for field in ('historical_var','historical_es','ewma_normal_var'):
            self.assertEqual(r[0][field],s[0][field])
        self.assertNotEqual(r[0]['gross_loss'],s[0]['gross_loss'])

    def test_full_diagnostics_and_fixed_base(self):
        result=run(self.records[:165],repetitions=100)
        n=len(result['factor_rows'])
        self.assertEqual(n,44)
        self.assertEqual(len(result['risk_rows']),n*3)
        for r in result['risk_rows']:
            self.assertLess(r['last_training_end'],r['as_of'])
        for s in STRATEGIES:
            summary=next(r for r in result['sensitivity'] if r['strategy']==s and r['scenario']=='base')
            self.assertEqual(summary['total_return'],result['base']['summary'][s]['total_return'])
        self.assertEqual(set(result['bootstrap']['min_variance']),{'5','10','20'})


if __name__=='__main__': unittest.main()
