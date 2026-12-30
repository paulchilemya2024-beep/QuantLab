# QuantLab | Quantitative Research & Backtesting

**v0.3 — Financial machine learning and chronological forecast evaluation.**

An educational research platform for studying financial time series, machine learning evaluation, portfolio risk, and execution assumptions. No live trading. The v0.1 backtest uses fictional prices by default. The v0.2 research module includes a small documented Federal Reserve H.10 spot FX excerpt, separate from the backtest. No claims of predictive edge or live market performance.

## Run (Windows PowerShell)

From this folder with Python 3.10 or newer:

```powershell
py -m unittest discover -s tests -v
py -m quantlab --out reports/demo
py -m quantlab --cost-bps 25 --out reports/higher_cost
py -m quantlab.research --out reports/research
py -m quantlab.ml --out reports/ml
```

On Linux/macOS replace `py` with `python3`. No external packages required for core v0.3. Reports include SHA-256 provenance, period-level simulated trades and equity for strategy and benchmark, forecast records and JSON summaries. Output files are regenerated on each run in the selected directory.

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
| 3 (v0.3) | Regression, forward labels, leakage, classical ML | Expanding-window forecast baselines |
| 4 | Portfolio construction, covariance, drawdown, Sharpe, stress tests | Multi-asset risk engine |
| 5 | Slippage, turnover, liquidity, robustness, experiment tracking | Research report with honest limitations |
| 6 | Reproducible pipelines and CI, interactive research dashboard | Portfolio-ready system |

Read [Lesson 1](lessons/01_foundations.md) before extending the code. Reproducibility and credible negative results are more valuable than a deceptively profitable backtest.

## v0.3: Financial ML forecast experiment

The separate ML module uses a fixed 521-date H.10 FX excerpt from 2000–2001 (see [provenance](examples/SOURCES.md)). It predicts the next aligned EUR/USD return and probability that it is positive using six trailing features: last return, five-interval mean and five-interval sample volatility for each currency. No feature uses the forward target. Discontinuous intervals are not combined. Forecast rows are chronological, and the training labels must finish strictly before a block's first forecast date. The scaler is fitted on training data only. Models refit every 20 eligible forecast rows after at least 160 training examples. Parameters are fixed, not selected against reported forecast results.

See [the experimental results](examples/ML_REPORT.md): 335 walk-forward forecasts; the linear and logistic models do not outperform the corresponding simple baselines. Negative results are retained rather than hiding them or optimizing against evaluation data.

Core models: zero forecast, training-window mean, L2-regularized linear regression (ridge), training-window positive class frequency, and L2-regularized logistic regression, with both learned models implemented in Python via batch gradient descent. Regression metrics: RMSE, MAE and relative squared-error skill versus zero; classification metrics: accuracy, Brier score, log loss. Output includes fold audit dates, predictions, metrics and the source hash. Forecasts are not executable trading signals; quote publication timing is not verified, costs are not assessed here, and there is no independent external holdout. See [Lesson 3](lessons/03_financial_ml.md).

Optional XGBoost regression comparison (install in a virtual environment with a supported Python version):

```powershell
py -m pip install -r requirements-optional.txt
py -m quantlab.ml --xgboost --out reports/ml_xgb
```

The core implementation requires no libraries. XGBoost is optional and the additional comparison is configured in CI. To analyze your own authorized longer dataset, pass `--csv` using the same `date,EUR_USD,GBP_USD` schema. Do not treat the fixed historical example as proof of present-day predictive edge.
