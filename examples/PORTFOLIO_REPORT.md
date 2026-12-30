# v0.4: Portfolio research and risk report

## Experimental design

The three historical USD-quoted FX series come from the Board of Governors H.10 tables (see [sources](SOURCES.md)). The January 2000–December 2001 excerpt contains 521 date rows, 19 shared ND dates and 501 contiguous aligned observation-to-observation returns. The first 120 intervals estimate the mean vector and sample covariance; the preceding interval ending at the allocation origin is conservatively purged. First allocation origin 2000-06-23 (last training end 2000-06-22); 380 evaluated intervals through 2001-12-31 and 19 rebalances. Fully invested long-only, exact equal thirds benchmark, 5%-increment (231 candidate) grid, gamma=5 and rebalance every 20 intervals. Costs: 10 bps per one-way reallocation, including initial acquisition, no terminal liquidation. Parameters held fixed; no claims of optimized hyperparameters.

## Realized retrospective results

| Strategy | Total net return | Annualized volatility | Max drawdown | Sharpe (zero RF) | Cumulative one-way turnover |
|---|---:|---:|---:|---:|---:|
| Equal weight | -7.34% | 8.39% | 11.38% | -0.56 | 113.38% |
| Grid minimum variance | -6.04% | 7.73% | 11.21% | -0.50 | 187.76% |
| Grid mean-variance utility | -21.94% | 10.22% | 24.23% | -1.56 | 935.04% |

Minimum variance lowered realized volatility in this sample versus equal weight. All simulated portfolios lost money. Mean-variance optimization was particularly sensitive to estimated means and had much higher turnover. No causal claim or statistical significance is established. The relatively small asset universe shares a common USD exposure and should not be interpreted as a diversified real investment portfolio.

## Initial frontier and risk estimates

At the first origin, 19 grid portfolios are non-dominated by estimated arithmetic annualized mean and variance. The minimum-variance grid candidate had estimated 7.37% annualized volatility and -16.26% arithmetic annualized mean; the other end (100% GBP) had 8.24% volatility and -15.19% mean. These are training-window estimates, not the realized results above. All estimated means are negative; the optimizer is constrained to hold exposure, not cash.

| Initial portfolio | EUR | GBP | AUD | Historical VaR 95% | Historical ES 95% | Normal MC VaR 95% | Normal MC ES 95% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Equal weight | 33.33% | 33.33% | 33.33% | 0.703% | 1.124% | 0.880% | 1.090% |
| Min variance | 15% | 60% | 25% | 0.759% | 1.047% | 0.830% | 1.027% |
| Mean variance | 15% | 85% | 0% | 0.892% | 0.986% | 0.889% | 1.102% |

Risk horizons are one matched observation interval. 5,000 normal Monte Carlo scenarios per strategy/rebalance emulate the estimated scalar portfolio distribution; they do not address fat tails. Historical ES uses six equivalent tail observations in the 120-interval window. The realized next-interval sample has only 19 risk forecasts per strategy; historical and normal VaR exceedances were respectively 2/2 for equal weight, 1/1 for minimum variance and 2/2 for mean variance. Too few forecasts to establish calibration. Under the hypothetical common -5% USD-quote shock, all fully invested portfolios lose 5% before costs. The initial EUR-specific -10% shock produces losses of 3.33%, 1.50%, and 1.50% respectively.

## Cost sensitivity (fixed weights and parameters)

| Strategy | Total return at 10 bps | Total return at 25 bps |
|---|---:|---:|
| Equal weight | -7.34% | -7.49% |
| Min variance | -6.04% | -6.30% |
| Mean variance | -21.94% | -23.02% |

The higher-turnover model experienced the largest cost impact. These are hypothetical spot-mark paths; bid/ask execution, actual transaction costs, carry and release availability are unverified. The sample is old and limited, annualization uses the 252-interval approximation, and there is no independent external holdout.

## Reproduction

```powershell
py -m unittest discover -s tests -v
py -m quantlab.portfolio --out reports/portfolio
py -m quantlab.portfolio --cost-bps 25 --out reports/portfolio_cost25
```

31 unit tests passed locally, including historical data alignment, grid constraints, variance, efficient frontier, seed reproducibility, tail loss arithmetic, temporal cutoff, portfolio drift, cost and missing-interval behavior. Generated CSVs and JSON outputs stay local; this report documents key results.
