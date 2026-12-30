# QuantLab | Quantitative Research & Backtesting

**v0.2 — Real historical FX data, alignment and descriptive statistics.**

An educational research platform for studying financial time series, machine learning evaluation, portfolio risk, and execution assumptions. No live trading. The v0.1 backtest uses fictional prices by default. The v0.2 research module includes a small documented Federal Reserve H.10 spot FX excerpt, separate from the backtest. No claims of predictive edge or live market performance.

## Run (Windows PowerShell)

From this folder with Python 3.10 or newer:

```powershell
py -m unittest discover -s tests -v
py -m quantlab --out reports/demo
py -m quantlab --cost-bps 25 --out reports/higher_cost
py -m quantlab.research --out reports/research
```

On Linux/macOS replace `py` with `python3`. No external packages required for v0.2. Reports include SHA-256 provenance, period-level simulated trades and equity for strategy and benchmark, and JSON summaries. Output files are regenerated on each run in the selected directory.

To use legitimate historical data you have authorization to use:

```powershell
py -m quantlab --csv path/to/prices.csv --out reports/historical
```

Required schema: `date,open,close`, one row per trading session, strictly increasing ISO dates and positive finite prices. Both open and close must use the same corporate-action adjustment convention. This version cannot verify holidays, missing sessions, splits, dividends, symbol coverage, or your provider's license; check these before research. Data are assumed daily, and annualization uses 252 sessions. The FX sample is not suitable as OHLC backtest input.

## v0.2: Research with historical exchange rates

The default research command reads 42 dated H.10 records, preserving two shared missing dates. See [data provenance](examples/SOURCES.md) and the [reproducible research report](examples/RESEARCH_REPORT.md). It reports aligned spot-rate returns, sample volatility, quantiles, lag-one correlation, cross-asset correlation and covariance, and trailing volatility. Returns are paired over identical intervals rather than matching independent arrays. No forward-filling or synthetic prices are substituted. Gaps greater than 4 calendar days are excluded, and asymmetric missing observations reset the previous interval. Inspect the quality report: this heuristic is not an exchange calendar.

For larger research samples, download the daily DEXUSEU and DEXUSUK CSV files from FRED, then run:

```powershell
py -m quantlab.research --eur-csv data/DEXUSEU.csv --gbp-csv data/DEXUSUK.csv --out reports/fred
```

Expected columns are `observation_date,DEXUSEU` and `observation_date,DEXUSUK`. Only their overlapping date range is considered. A combined CSV can instead be passed with `--csv` using `date,EUR_USD,GBP_USD`. Both input types are user-supplied and not independently authenticated by the software. No external network required. See [Lesson 2](lessons/02_statistics.md) for interpretation. The tiny bundled historical sample is for teaching, not ML training or trading conclusions.

## Research timeline

```text
close(t-1): calculate trailing momentum
     |
open(t): rebalance to long (1) or cash (0), charge transaction cost
     |
open(t+1): mark equity and calculate interval return
```

The passive benchmark begins on the same date and pays the same entry cost. Cash earns zero. Final holdings are marked, not forcibly liquidated. Short selling, leverage, taxes and market impact are excluded. A fixed cost in basis points is a simplified assumption. The demo is not an out-of-sample test and cannot establish an investment edge.

## Learning roadmap

| Stage | Topics | Deliverable |
|---|---|---|
| 1 (v0.1) | Prices, returns, signals, look-ahead bias, costs, risk metrics | Deterministic baseline and tests |
| 2 (v0.2) | Historical FX observations, missing data, exploratory statistics, correlations | Data-quality and research report |
| 3 | Regression, time-series splits, forward labels, leakage, classical ML | Walk-forward forecast baselines |
| 4 | Portfolio construction, covariance, drawdown, Sharpe, stress tests | Multi-asset risk engine |
| 5 | Slippage, turnover, liquidity, robustness, experiment tracking | Research report with honest limitations |
| 6 | Reproducible pipelines and CI, interactive research dashboard | Portfolio-ready system |

Read [Lesson 1](lessons/01_foundations.md) before extending the code. Reproducibility and credible negative results are more valuable than a deceptively profitable backtest.
