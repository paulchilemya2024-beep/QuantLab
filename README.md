# QuantLab | Quantitative Research & Backtesting

**v0.1 — Market data, returns, and a leakage-aware baseline.**

An educational research platform for studying financial time series, machine learning evaluation, portfolio risk, and execution assumptions. No live trading. All supplied prices are fictional; no claims of predictive edge or market performance.

## Run (Windows PowerShell)

From this folder with Python 3.10 or newer:

```powershell
py -m unittest discover -s tests -v
py -m quantlab --out reports/demo
py -m quantlab --cost-bps 25 --out reports/higher_cost
```

On Linux/macOS replace `py` with `python3`. No external packages required for v0.1. Reports include input data, SHA-256 provenance, period-level trades and equity for strategy and benchmark, and a JSON metric summary. Output files are regenerated on each run in the selected directory.

To use legitimate historical data you have authorization to use:

```powershell
py -m quantlab --csv path/to/prices.csv --out reports/historical
```

Required schema: `date,open,close`, one row per trading session, strictly increasing ISO dates and positive finite prices. Both open and close must use the same corporate-action adjustment convention. This version cannot verify holidays, missing sessions, splits, dividends, symbol coverage, or your provider's license; check these before research. Data are assumed daily, and annualization uses 252 sessions. No real data is bundled.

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
| 1 (this release) | Prices, returns, signals, look-ahead bias, costs, risk metrics | Deterministic baseline and tests |
| 2 | Real licensed historical data, adjustments, exploratory statistics, correlations | Data-quality and research report |
| 3 | Regression, time-series splits, forward labels, leakage, classical ML | Walk-forward forecast baselines |
| 4 | Portfolio construction, covariance, drawdown, Sharpe, stress tests | Multi-asset risk engine |
| 5 | Slippage, turnover, liquidity, robustness, experiment tracking | Research report with honest limitations |
| 6 | Reproducible pipelines and CI, interactive research dashboard | Portfolio-ready system |

Read [Lesson 1](lessons/01_foundations.md) before extending the code. Reproducibility and credible negative results are more valuable than a deceptively profitable backtest.
