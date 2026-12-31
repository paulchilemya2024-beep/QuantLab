# QuantLab | Quantitative Research & Backtesting

**v1.0 | Integrated quantitative research and execution workbench.**

A quantitative research platform for financial time series, machine learning evaluation, portfolio risk, and execution assumptions. No live trading. The v0.1 backtest uses fictional prices by default. The v0.2 research module includes a small documented Federal Reserve H.10 spot FX excerpt, separate from the backtest. No claims of predictive edge or live market performance.

## Quick start

No credentials or third-party Python dependencies are needed for the core research workflow.

```powershell
py -m quantlab.platform run --profile full
py -m quantlab.platform serve
```

Open **http://127.0.0.1:8765**. Select a completed experiment to view portfolio risk, model diagnostics, derivatives, order-book statistics and execution scenarios. The workbench records parameters, output provenance and artifact hashes. It is local-only by default.

![QuantLab v1.0 workbench with completed full experiment and historical portfolio chart](examples/workbench.png)

### Container workflow

```powershell
docker compose build
docker compose run --rm workbench run --profile full
docker compose up -d
# Open http://127.0.0.1:8765
docker compose down
```

The container runs as a non-root user, persists experiment records in a named volume, and publishes its port on host loopback only. The container binds internally to 0.0.0.0; do not expose it publicly. The native C++ validation and optional XGBoost are separate workflows, not part of the minimal image. Docker Desktop or a working Docker Engine is required.

## Research suite

| Module | Pipeline | Evidence |
|---|---|---|
| Backtesting | Deterministic signal and cost simulation | Strategy/benchmark reports |
| Financial statistics | Historical Federal Reserve FX alignment and covariance | [Research report](examples/RESEARCH_REPORT.md) |
| Forecasting | Chronological ridge/logistic benchmarks | [ML report](examples/ML_REPORT.md) |
| Portfolio | Long-only grid, risk and frontier | [Portfolio report](examples/PORTFOLIO_REPORT.md) |
| Robustness | Distinct-period diagnostics and bootstrap | [Robustness report](examples/ROBUSTNESS_REPORT.md) |
| Derivatives | Black-Scholes, CRR, Monte Carlo, Greeks | Model convergence artifacts |
| Microstructure | Python/C++ order-book replay | [Native validation](examples/MICROSTRUCTURE_REPORT.md) |
| Execution | Virtual event queue, fills, FIFO and P&L | [Execution report](examples/EXECUTION_REPORT.md) |

```mermaid
flowchart LR
  B[Research dashboard] --> A[HTTP API]
  A --> R[(SQLite experiment registry)]
  A --> W[Research worker]
  W --> S[Eight Python research modules]
  S --> D[(Run-specific CSV and JSON)]
  S --> H[SHA-256 manifest]
  D --> A
  H --> A
  M[Seeded market events] --> C[C++17 matching engine]
  M --> P[Python reference book]
  C --> V[Exact replay validation]
  P --> V
  P --> S
```

## Release validation

```powershell
py -m unittest discover -s tests -v
py -m quantlab.release --root reports/release_validation
py -m native.validate --count 10000
py -m quantlab.platform verify --root reports/release_validation --run-id RUN_ID
```

The release integration test submits a real asynchronous HTTP experiment, downloads each file and verifies its SHA-256 and size, runs the same profile again, and compares every CSV/JSON artifact and dashboard byte hash. Execution logs are integrity-checked but excluded from determinism comparison. This is a same-machine/runtime reproducibility check, not a cross-platform numerical identity guarantee. The verification command detects missing, changed and unexpected listed-format artifacts and changed dashboards for v1.0 runs; it distinguishes current source fingerprints from recorded ones. Older runs lack a dashboard hash. A manifest is a local integrity record, not a signed or tamper-proof audit trail.

See [v1.0 release validation](examples/RELEASE_VALIDATION.md) and [CHANGELOG](CHANGELOG.md). CI exercises Python on Windows/Linux, an independent C++ replay, optional XGBoost, the integrated release check, and a container smoke test.

## Run (Windows PowerShell)

From this folder with Python 3.10 or newer:

```powershell
py -m unittest discover -s tests -v
py -m quantlab --out reports/demo
py -m quantlab --cost-bps 25 --out reports/higher_cost
py -m quantlab.research --out reports/research
py -m quantlab.ml --out reports/ml
py -m quantlab.portfolio --out reports/portfolio
py -m quantlab.robustness --out reports/robustness
py -m quantlab.derivatives --out reports/derivatives
py -m quantlab.microstructure --out reports/microstructure
py -m quantlab.execution --out reports/execution
```

On Linux/macOS replace `py` with `python3`. No external packages required for the core Python modules. Reports include SHA-256 provenance, period-level simulated trades and equity for strategy and benchmark, forecast records and JSON summaries. Output files are regenerated on each run in the selected directory.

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

Expected columns are `observation_date,DEXUSEU` and `observation_date,DEXUSUK`. Only their overlapping date range is considered. A combined CSV can instead be passed with `--csv` using `date,EUR_USD,GBP_USD`. Both input types are user-supplied and not independently authenticated by the software. No external network required. The small bundled historical sample is used to verify research and data-quality behavior, not to establish a trading edge.

## Research timeline

```text
close(t-1): calculate trailing momentum
     |
open(t): rebalance to long (1) or cash (0), charge transaction cost
     |
open(t+1): mark equity and calculate interval return
```

The passive benchmark begins on the same date and pays the same entry cost. Cash earns zero. Final holdings are marked, not forcibly liquidated. Short selling, leverage, taxes and market impact are excluded. A fixed cost in basis points is a simplified assumption. The demo is not an out-of-sample test and cannot establish an investment edge.

## v0.3: Financial ML forecast experiment

The separate ML module uses a fixed 521-date H.10 FX excerpt from 2000–2001 (see [provenance](examples/SOURCES.md)). It predicts the next aligned EUR/USD return and probability that it is positive using six trailing features: last return, five-interval mean and five-interval sample volatility for each currency. No feature uses the forward target. Discontinuous intervals are not combined. Forecast rows are chronological, and the training labels must finish strictly before a block's first forecast date. The scaler is fitted on training data only. Models refit every 20 eligible forecast rows after at least 160 training examples. Parameters are fixed, not selected against reported forecast results.

See [the experimental results](examples/ML_REPORT.md): 335 walk-forward forecasts; the linear and logistic models do not outperform the corresponding simple baselines. Negative results are retained rather than hiding them or optimizing against evaluation data.

Core models: zero forecast, training-window mean, L2-regularized linear regression (ridge), training-window positive class frequency, and L2-regularized logistic regression, with both learned models implemented in Python via batch gradient descent. Regression metrics: RMSE, MAE and relative squared-error skill versus zero; classification metrics: accuracy, Brier score, log loss. Output includes fold audit dates, predictions, metrics and the source hash. Forecasts are not executable trading signals; quote publication timing is not verified, costs are not assessed here, and there is no independent external holdout.

Optional XGBoost regression comparison (install in a virtual environment with a supported Python version):

```powershell
py -m pip install -r requirements-optional.txt
py -m quantlab.ml --xgboost --out reports/ml_xgb
```

The core implementation requires no libraries. XGBoost is optional and the additional comparison is configured in CI. To analyze your own authorized longer dataset, pass `--csv` using the same `date,EUR_USD,GBP_USD` schema. Do not treat the fixed historical example as proof of present-day predictive edge.

## v0.4: Portfolio construction and risk

The historical sample now joins EUR/USD, GBP/USD and AUD/USD by exact date. The portfolio research command estimates arithmetic mean returns and sample covariance on a trailing 120-interval window, excluding the interval ending at the allocation origin. It rebalances every 20 evaluation intervals, comparing equal weight, global minimum variance and mean-variance utility (risk aversion gamma=5) on a 5%-increment long-only fully-invested grid. The optimizer is exhaustive **on the grid**, not a continuous quadratic-programming solver; 231 candidate allocations are considered. The equally weighted benchmark uses exact thirds and is not restricted to the grid. Weights drift between rebalances, and turnover is half the L1 weight change (initial exposure costs one unit). A 10-bps proxy fee per one-way notional traded is deducted before returns; no terminal liquidation, FX interest/carry, leverage, shorting, or fill/price availability model. The study is an illustrative retrospective spot mark-to-mark experiment, not executable strategy evidence.

Risk reports include the initial training-window efficient frontier (non-dominated grid points), one-interval historical 95% VaR and fractional-tail expected shortfall, normal Monte Carlo (seeded 5,000 scenarios per rebalance/strategy), realized gross-loss exceedances at each rebalance only, hypothetical stress shocks, cost/turnover, drawdown and equity. Annualization assumes 252 comparable intervals. Outputs include `paths.csv`, `efficient_frontier.csv`, `risk_forecasts.csv`, `rebalance_audit.json` and `summary.json`, with training cutoffs and input hashes. Historical VaR uses the empirical nearest-rank loss quantile; ES averages the worst tail mass with fractional boundary weight. Simulated normal tails assume a fixed distribution and can understate extreme loss risk. The very small breach sample does not support calibration conclusions. For user data use `--csv` with `date,EUR_USD,GBP_USD,AUD_USD`; discontinuous aligned returns are rejected rather than silently treating missing intervals as zero.

See the [v0.4 portfolio report](examples/PORTFOLIO_REPORT.md) for 380 evaluation intervals, initial frontier and tail risk estimates, and 10 versus 25 bps cost sensitivity. All three portfolios lost money in this historical excerpt. The minimum-variance allocation reduced observed volatility; the mean-variance utility model underperformed. These are conditional research findings, not investment recommendations.

## v0.5: Advanced research and robustness

Repeat the fixed v0.4 allocation rules in the separate 2002–2003 H.10 excerpt (522 date rows). The 120-return lookback, 20-interval rebalance, 5% weight grid, gamma=5 and base 10-bps one-way cost remain fixed. Model state is initialized on the new period's own warm-up data; no 2000–2001 observations are used. This is a retrospective replication, not a prospective blind experiment. The v0.5 diagnostics themselves are exploratory.

- Factor attribution: trailing-window OLS EUR/USD return on the average GBP/USD and AUD/USD return (excluding EUR), estimating alpha and beta on strictly prior returns. The realized contemporaneous factor is used only for conditional attribution, not claimed as a forecast or causal driver.
- Volatility regime: recent 20-return basket volatility versus the median of earlier 20-return windows in the 120-return history. High/low labels are calculated strictly before the evaluation interval.
- Daily risk: historical VaR/ES and zero-mean EWMA-normal VaR (decay 0.94), using prior asset return vectors evaluated under the current portfolio weights. Compare actual gross-loss breaches on every evaluation interval, including by regime.
- Paired circular moving-block bootstrap: 2,000 seeded resamples of already-evaluated net-return differences versus equal weight, fixed block sizes 5, 10 and 20. Report 95% percentile intervals of annualized arithmetic mean difference, not a confidence interval for compounded performance or a refitted strategy.
- Execution sensitivity: reprice identical weight/turnover paths at 0, 10, 25 and 50 bps plus an illustrative volatility/turnover impact proxy. No actual order book, liquidity, spread, or fill data is available; the proxy is hypothetical and does not establish real trading costs.

Outputs: `summary.json`, `paths.csv`, `factor_attribution.csv`, `daily_risk.csv`, `sensitivity.csv`. Input hash and experiment settings are recorded; fixed historical sample is documented in [sources](examples/SOURCES.md). Annualization is approximate, FX carry and point-in-time publication availability remain unverified, and the bootstrap cannot account for parameter selection or regime changes.

See the [v0.5 robustness report](examples/ROBUSTNESS_REPORT.md): on the distinct evaluation period, minimum variance again reduced realized volatility, while equal weight had the highest retrospective total return. All paired block-bootstrap intervals for mean differences include zero. Daily risk diagnostics and cost sensitivity are reported without claiming statistical significance or live profitability.

## v0.6: Open the interactive workbench

```powershell
py -m quantlab.platform run --profile full
py -m quantlab.platform serve
```

Visit **http://127.0.0.1:8765**. The overview compares historical equity paths, risk and strategy outcomes. Forecast evaluation shows fold-level RMSE, regression/probability benchmarks and training cutoff audits. Portfolio risk shows VaR breaches, bootstrap intervals, cost sensitivity, the initial frontier and factor attribution. New experiment launches an async run; experiment history selects completed runs and downloads artifacts. No external libraries, API credentials, market data service, or network access required. Core ML remains from-scratch ridge/logistic; optional XGBoost is separate. If port 8765 is occupied, use `--port 8766` and open the corresponding local URL.

```mermaid
flowchart LR
  UI[Browser dashboard] -->|HTTP JSON| API[Loopback research API]
  API --> DB[(SQLite run registry)]
  API --> Worker[Single server worker]
  Worker --> CLI[Existing research modules v0.1–v0.5]
  Data[(Historical FX and synthetic fixtures)] --> CLI
  CLI --> Store[Run-specific CSV JSON logs]
  Worker --> Manifest[Source and artifact SHA-256 manifest]
  Store --> API
  Manifest --> API
```

Profiles: `full` (all stages), `portfolio` (customizable cost/risk aversion), `ml`, `robustness`, `derivatives`, `microstructure`, `execution`. The API creates a unique run directory and records UTC times, stage status, parameters, version and errors in SQLite. A completed run is not rerunnable under the same ID; create a new ID. Artifacts include execution logs and summary files; the manifest stores code/data and artifact hashes. `GET /api/health`, `GET /api/runs`, `GET /api/runs/{id}`, `POST /api/runs` (JSON `{"profile":"portfolio","cost_bps":10,"gamma":5}`), and `GET /api/runs/{id}/artifact/{stage}/{filename}` are supported. Downloads are allowlisted and hash-verified. Run outputs under `reports/platform/` are ignored by Git. `py -m quantlab.platform list` lists recent experiments.

This is a local research workbench, not a secure production service. Its default listener is loopback-only, and the container publishes to host loopback. It has no user authentication, durable distributed queue, interrupted-run recovery, or live-data feeds. Server shutdown during a job may leave a running record. Forecast monitoring is retrospective, not a live alert system. All FX studies retain the limitations documented in earlier versions.


## v0.7 | Derivatives pricing lab

Model hypothetical European calls and puts with Black-Scholes-Merton, price European and American exercise with a recombining CRR tree, and compare antithetic Monte Carlo estimates with approximate 95% confidence intervals. Calculate delta, gamma, vega, theta and rho analytically, and recover volatility from synthetic European premiums by bounded bisection. Reports include pricing assumptions, put-call parity residual, convergence CSV and spot sensitivity CSV. The default example uses spot 100, strike 100, one year, 5% continuously compounded rate, 20% volatility and no dividend yield.

```powershell
py -m quantlab.derivatives --spot 105 --strike 100 --volatility 0.30 --maturity 0.5 --out reports/option_scenario
py -m quantlab.platform run --profile derivatives
py -m quantlab.platform serve
```

Open the Options pricing view. The full pipeline includes eight research stages, while the derivatives profile runs only options pricing using the default contract. Use the standalone CLI for alternate contract inputs. No observed prices, market calibration, live trading or claims of investment performance. Expired contracts and extreme numeric inputs are outside the supported domain.


## v0.8 | Market microstructure and native order matching

Deterministic, price-time priority matching for a single hypothetical instrument, in integer price ticks and quantities. Limit orders cross eligible opposite-side quotes at the resting maker price; remaining limit quantity rests. Market orders consume available liquidity and discard unmatched remainder. Cancel removes the remaining quantity by active ID. IDs cannot be reused. No crossed book persists after an event. Empty best quotes are encoded as zero; spread is blank unless both quotes exist.

The Python reference implementation provides complete replay artifacts and research statistics. The independent C++17 engine uses ordered price maps, per-price FIFO linked lists, an active ID hash index and cached level quantities. Price-level insert/remove is O(log P), ID lookup expected O(1), FIFO access O(1); matching traverses resting orders and removes depleted levels. No assertion of exchange-equivalent or production latency. The Python implementation uses ordered dictionaries and scans price keys for best quotes.

```powershell
py -m quantlab.microstructure --count 2000 --seed 42 --out reports/microstructure
py -m quantlab.platform run --profile microstructure
py -m quantlab.platform serve
py -m native.validate --count 10000
```

The native validation command requires a C++17 compiler (default g++); pass --compiler to select a compatible GCC/Clang executable. It compiles with -O3, checks all fill and snapshot records against the Python reference on three independently seeded event streams, then measures a repeated in-memory replay with a quantity checksum. See [native validation report](examples/MICROSTRUCTURE_REPORT.md). The dashboard uses the portable Python engine, not the native binary.

Event CSV schema: event,id,side,price_ticks,quantity. Canonical unquoted rows; ADD uses B/S, positive price and quantity, MARKET uses B/S, price 0 and positive quantity, CANCEL uses the resting order ID, side -, price 0, quantity 0. Input integers are bounded at 1 billion and IDs positive. Use --csv to replay a valid stream. Artifacts include events.csv, fills.csv, snapshots.csv and summary.json. The simulation does not model exchange/network latency, participant identities, hidden liquidity, auction rules, actual market data or market impact beyond consuming existing synthetic book depth.


## v0.9 | Event-driven execution simulation

The execution module uses the portable v0.8 price-time-priority book, a virtual millisecond clock and a heap queue ordered by event time, event priority and insertion sequence. Every millisecond a seeded quote tape refreshes three price levels on either side and may submit a small noise market order. Market refresh precedes previously scheduled arrivals at equal timestamps; quote capture precedes observation delivery, and marking follows both. A zero-delay arrival scheduled by a decision runs after that decision, before the mark. No decisions access uncaptured or undelivered observations. Each scenario has its own book and ledger but the same seeded exogenous quote instructions.

A fixed demonstration rule targets either zero or the long-only inventory cap based on the sign of the change between delivered midpoints, with at most one order pending. Market orders consume available depth on arrival, not on decision; unmatched remainder is canceled. Position changes on fills only. Orders that would arrive after the horizon are not submitted. A FIFO ledger records realized and unrealized P&L, including proportional per-fill fees, using integer tick-basis-point monetary units internally. Equity P&L = cash change + marked inventory = realized + unrealized. Initial cash change is zero, no capital constraint is modeled, no terminal liquidation; last two-sided midpoint is used when either quote is absent and mark age is reported.

Signed adverse slippage uses executed prices versus the **observed** midpoint, weighted by filled units. For orders with an arrival midpoint it is decomposed into observed-to-arrival price movement and arrival-midpoint-to-fill liquidity cost. Fees are separate. Simulated delays are virtual, not measured network or exchange latency. The comparison retains scenario-specific strategy trajectories and order quantities, so it does not isolate a causal delay effect.

```powershell
py -m quantlab.execution --steps 400 --seed 42 --fee-bps 2 --delays 0 2 5 --out reports/execution
py -m quantlab.platform run --profile execution
py -m quantlab.platform serve
```

The dashboard shows marked P&L, inventory, fill ratio, slippage and a movement/liquidity breakdown. Outputs: `market_tape.csv`, `noise_orders.csv`, `observations.csv`, `orders.csv`, `fills.csv`, `equity.csv`, `summary.json`. The standalone CLI supports alternate synthetic settings; platform uses the fixed default scenarios. See [execution validation report](examples/EXECUTION_REPORT.md). The simulation uses artificial liquidity replacement, no real prices, no venue routing or endogenous participant response other than depletion of the book before the next refresh, no capital limit, and no predictive edge claim.
