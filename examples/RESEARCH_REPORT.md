# v0.2: Reproducible exploratory research

Research question: How did the two USD-quoted currencies move together in this small historical sample?

Run `py -m quantlab.research --out reports/research`. Source: [Federal Reserve H.10 sample notes](SOURCES.md). This fixed excerpt covers January 3 through February 29, 2000. Of 42 date rows, 40 have both rates and two report no data. There are 39 paired observation-to-observation returns. No artificial zeros or forward fills.

| Metric | EUR/USD | GBP/USD |
|---|---:|---:|
| Sample mean return | -0.1296% | -0.0770% |
| Sample interval volatility | 0.7816% | 0.5257% |
| Approximate annualized volatility (252) | 12.41% | 8.35% |
| Positive return fraction | 35.90% | 43.59% |
| Empirical 5th percentile | -1.2943% | -0.8446% |
| Lag-one Pearson correlation | 0.1217 | 0.0313 |

Cross-series Pearson correlation: **0.6459**. Sample covariance of decimal returns: **0.0000265365**. The currency pairs moved together to a moderate positive degree during this specific period. EUR/USD showed more dispersion. Shared USD exposure may contribute, but this experiment does not establish causation. With only 39 returns, observations are insufficient for robust tail estimation, inference about predictability, or investment decisions. Spot observations have no modeled trading execution, and annualization is approximate. The next stage needs a substantially longer series and chronological out-of-sample evaluation.

Local verification: 14 automated tests passed on Python 3.14, including the original nine backtest tests. CI is configured on Windows and Linux; remote status must be checked separately.
