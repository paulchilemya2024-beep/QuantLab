import math
import tempfile
import unittest
from pathlib import Path
from datetime import date, timedelta
from quantlab.research import SAMPLE, ASSETS, read_series, merge_fred, align_returns, analyze, quantile, corr


class ResearchTests(unittest.TestCase):
    def test_real_excerpt(self):
        records, quality = align_returns(read_series(SAMPLE, ASSETS))
        self.assertEqual(quality['input_dates'], 42)
        self.assertEqual(quality['shared_missing_dates'], 2)
        self.assertEqual(quality['aligned_returns'], 39)
        self.assertAlmostEqual(records[0]['EUR_USD_return'], 1.0309 / 1.0155 - 1)
        self.assertAlmostEqual(records[0]['GBP_USD_log_return'], math.log(1.6370 / 1.6270))
        report = analyze(records, 10)
        self.assertIsNone(records[8]['EUR_USD_rolling_volatility'])
        self.assertIsNotNone(records[9]['EUR_USD_rolling_volatility'])
        self.assertTrue(-1 <= report['pearson_return_correlation'] <= 1)

    def test_partial_missing_and_large_gap(self):
        d = date(2024, 1, 1)
        offsets = [0, 1, 2, 3, 4, 12, 13, 14]
        vals = [(1,2),(2,4),(None,4),(4,8),(5,10),(6,12),(7,14),(8,16)]
        rows = {d+timedelta(days=i): v for i,v in zip(offsets, vals)}
        records, quality = align_returns(rows)
        self.assertEqual(quality['partial_missing_dates'], 1)
        self.assertEqual(quality['excluded_gaps_over_4_days'], 1)
        self.assertEqual(len(records), 4)
        analyze(records, 2)
        self.assertIsNone(records[1]['EUR_USD_rolling_volatility'])
        self.assertIsNotNone(records[-1]['EUR_USD_rolling_volatility'])

    def test_correlation_quantile(self):
        self.assertAlmostEqual(corr([1,2,3], [6,4,2]), -1)
        self.assertIsNone(corr([1,1,1], [1,2,3]))
        self.assertAlmostEqual(quantile([0,10], .05), .5)

    def test_fred_alignment(self):
        with tempfile.TemporaryDirectory() as tmp:
            e, g = Path(tmp)/'e.csv', Path(tmp)/'g.csv'
            e.write_text('observation_date,DEXUSEU\n2020-01-01,1\n2020-01-02,1.1\n2020-01-03,.\n')
            g.write_text('observation_date,DEXUSUK\n2020-01-02,2\n2020-01-03,2.1\n2020-01-04,2.2\n')
            rows = merge_fred(e,g)
            self.assertEqual(list(rows), [date(2020,1,2), date(2020,1,3)])
            self.assertEqual(rows[date(2020,1,3)], (None,2.1))

    def test_invalid_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'input.csv'
            for content in ['2020-01-01,NaN,2', '2020-01-01,-1,2',
                            '2020-01-02,1,2\n2020-01-01,1,2',
                            '2020-01-01,1,2\n2020-01-01,1,2']:
                p.write_text('date,EUR_USD,GBP_USD\n'+content)
                with self.assertRaises(ValueError):
                    read_series(p, ASSETS)


if __name__ == '__main__':
    unittest.main()
