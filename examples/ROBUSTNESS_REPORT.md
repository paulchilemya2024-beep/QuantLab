# v0.5: Advanced robustness report

## Design and independent-period replication

The fixed v0.4 rules were repeated on the distinct 2002–2003 Federal Reserve H.10 excerpt, without 2000–2001 data in model training. Source provenance: [SOURCES.md](SOURCES.md). There are 522 date rows, 20 shared ND dates, 501 aligned return intervals and 380 evaluation intervals starting 2002-06-25 and ending 2003-12-31 after 120 training intervals and a one-interval conservative purge. Allocation settings are unchanged: 5% grid, gamma=5, rebalance 20, 10-bps cost, long-only and fully invested. The second period is retrospective, not a prospective or blind experiment.

| Strategy | 2000–2001 total return (v0.4) | 2002–2003 total return (v0.5) | v0.5 annualized volatility | v0.5 maximum drawdown | v0.5 Sharpe (zero RF) |
|---|---:|---:|---:|---:|---:|
| Equal weight | -7.34% | 27.05% | 7.65% | 6.46% | 2.11 |
| Minimum variance | -6.04% | 24.78% | 7.28% | 6.47% | 2.05 |
| Mean-variance utility | -21.94% | 23.52% | 10.03% | 7.99% | 1.45 |

All three results improved in the new period, illustrating sensitivity to market conditions. Minimum variance again had the lowest realized volatility but no longer the highest total return. These are retrospective FX quote marks without carry or verified execution, not live performance or evidence of a robust edge.

## Factor attribution and volatility regimes

Trailing OLS estimates EUR/USD beta relative to the average contemporaneous GBP/USD and AUD/USD returns, excluding EUR from the proxy. The average beta across 380 evaluation intervals was 0.9572. This is conditional attribution, not forecast skill or causal identification. The 20-return volatility regime rule produced 162 low and 218 high observations. Residual RMSE was 0.383% in low and 0.466% in high volatility. Higher residual dispersion in the latter regime is descriptive evidence, not an inference of causality.

## Daily VaR diagnostics

One-interval gross-loss VaR was estimated on every evaluation interval under current weights, using strictly prior data. The nominal breach frequency is 5% (19 of 380); no assertion of statistical calibration follows from these counts.

| Strategy | Historical breaches | EWMA-normal breaches | High-regime historical | High-regime EWMA |
|---|---:|---:|---:|---:|
| Equal weight | 26/380 (6.84%) | 22/380 (5.79%) | 24/218 (11.01%) | 17/218 (7.80%) |
| Minimum variance | 28/380 (7.37%) | 19/380 (5.00%) | 24/218 (11.01%) | 16/218 (7.34%) |
| Mean variance | 28/380 (7.37%) | 22/380 (5.79%) | 23/218 (10.55%) | 14/218 (6.42%) |

EWMA-normal VaR had fewer exceedances on this sample, especially in the high-volatility regime, but no formal calibration or independence test was performed. A conservative VaR can also be too high in other conditions. The labels depend on an exploratory historical rule. VaR uses gross loss and unverified spot marks.

## Paired block bootstrap

2,000 resamples of already-evaluated paired net-return differences for each block size and comparison. Values below are annualized **arithmetic mean differences**, in percentage points, not compounded period returns. All six approximate percentile intervals include zero.

| Strategy vs equal weight | Observed difference | 5-interval blocks | 10-interval blocks | 20-interval blocks |
|---|---:|---:|---:|---:|
| Minimum variance | -1.23 pp | [-4.64, 2.45] | [-4.56, 2.10] | [-4.20, 2.30] |
| Mean-variance utility | -1.66 pp | [-9.61, 6.66] | [-9.62, 5.81] | [-10.42, 6.39] |

The intervals are consistent with either sign of the mean difference under conditional resampling assumptions. They do not prove equal performance or account for refitting, parameter selection, nonstationarity, or unobserved future regimes.

## Execution cost sensitivity

| Strategy | 0 bps | 10 bps | 25 bps | 50 bps | Volatility/turnover proxy |
|---|---:|---:|---:|---:|---:|
| Equal weight | 27.19% | 27.05% | 26.85% | 26.50% | 26.98% |
| Minimum variance | 25.02% | 24.78% | 24.43% | 23.84% | 24.69% |
| Mean variance | 24.23% | 23.52% | 22.46% | 20.70% | 23.13% |

The higher-turnover mean-variance rule is more sensitive to assumed costs. The proxy bps rate is 10 + 5 * lagged volatility ratio * sqrt(one-way turnover); it is hypothetical and not an empirically fitted spread, liquidity or market-impact model. Paths and weights remain fixed. All reported results omit carry and terminal liquidation.

## Reproduce

```powershell
py -m unittest discover -s tests -v
py -m quantlab.robustness --out reports/robustness
```

39 tests passed locally on Python 3.14. The shared input data hash and experiment settings are recorded in JSON. The 2002–2003 source is distinct but historical, the diagnostics are exploratory, and a broader study with verified decision-time data, other assets and pre-specified prospective criteria is still needed.
