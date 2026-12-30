import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from quantlab.data import Bar, synthetic_bars, validate, read_csv, write_csv
from quantlab.backtest import run
from quantlab.metrics import summarize


def bars(opens, closes):
    return [Bar(date(2024, 1, 1) + timedelta(days=i), o, c)
            for i, (o, c) in enumerate(zip(opens, closes))]


class Tests(unittest.TestCase):
    def test_determinism_and_csv(self):
        a = synthetic_bars(30, 17)
        self.assertEqual(a, synthetic_bars(30, 17))
        self.assertNotEqual(a, synthetic_bars(30, 18))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'demo.csv'
            write_csv(p, a)
            self.assertEqual(a, read_csv(p))

    def test_invalid_prices_and_dates(self):
        a = synthetic_bars(4)
        with self.assertRaises(ValueError):
            validate([a[0], a[0], a[2]])
        with self.assertRaises(ValueError):
            validate([Bar(a[0].date, float('nan'), 1), *a[1:]])

    def test_timing_and_cost(self):
        b = bars([100, 110, 100, 110, 99], [100, 110, 90, 120, 100])
        r = run(b, 1, 10)
        self.assertEqual([p.position for p in r], [1, 0])
        self.assertAlmostEqual(r[0].net_return, .0989)
        self.assertAlmostEqual(r[1].net_return, -.001)
        self.assertAlmostEqual(r[-1].equity, 1.0989 * .999)
        self.assertLess(r[0].signal_date, r[0].entry_date)
        self.assertLess(r[0].entry_date, r[0].mark_date)

    def test_future_close_not_used(self):
        b = bars([100, 100, 100, 100, 100], [100, 110, 90, 100, 90])
        changed = list(b)
        changed[2] = Bar(b[2].date, 100, 500)
        self.assertEqual(run(b, 1)[0], run(changed, 1)[0])

    def test_future_append_keeps_prefix(self):
        b = synthetic_bars(60)
        self.assertEqual(run(b[:40]), run(b)[:len(run(b[:40]))])

    def test_benchmark_dates_and_cost(self):
        b = synthetic_bars(80)
        s, m = run(b), run(b, benchmark=True)
        self.assertEqual([p.entry_date for p in s], [p.entry_date for p in m])
        self.assertEqual(sum(p.turnover for p in m), 1)
        self.assertTrue(all(p.position == 1 for p in m))

    def test_flat_metrics(self):
        b = bars([100]*6, [100]*6)
        m = summarize(run(b, 1))
        self.assertEqual(m['total_return'], 0)
        self.assertEqual(m['max_drawdown'], 0)
        self.assertIsNone(m['sharpe_zero_rf'])

    def test_drawdown_from_initial_capital(self):
        b = bars([100, 100, 100, 80, 90], [100]*5)
        m = summarize(run(b, 1, 0, benchmark=True))
        self.assertAlmostEqual(m['max_drawdown'], .2)
        self.assertAlmostEqual(m['total_return'], -.1)

    def test_reject_invalid_parameters(self):
        b = synthetic_bars(10)
        for l, c in [(0, 10), (20, 10), (2, -1), (2, 10000), (2, float('nan'))]:
            with self.subTest(lookback=l, cost=c), self.assertRaises(ValueError):
                run(b, l, c)


if __name__ == '__main__':
    unittest.main()
