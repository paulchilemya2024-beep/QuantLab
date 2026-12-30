# Lesson 2: Financial time series and statistical research

## 1. Understand the instrument before modeling

EUR/USD is the number of U.S. dollars per euro. GBP/USD is dollars per British pound. If EUR/USD goes from 1.10 to 1.12, the euro appreciates approximately 1.82% versus the dollar. The reverse quote is not the same return. Federal Reserve H.10 rates are historical spot observations, not trades, executable quotes or opening/closing stock prices.

Why currencies? They give two real time series whose units and shared USD denominator are known. They demonstrate co-movement without assuming a profitable strategy. Much more history and point-in-time availability data are needed for later predictive work.

## 2. Data quality is part of the mathematics

We align records by exact date, preserve missing values, skip shared missing dates and break the interval at one-sided missing records. Never fill a missing rate with the last value just to create a zero return. If assets are compared over different time intervals, the correlation does not mean what you think it means. Our gap heuristic is not a complete calendar model. Production-grade studies need a verified session calendar and source timestamps.

## 3. Mean and standard deviation

The arithmetic sample mean is sum(r)/n. It estimates the average observed return, not a promised future result. Sample variance is sum((r - mean)^2)/(n-1). Its square root is sample standard deviation, a measure of dispersion. We use n-1 because we estimated the sample mean from the same observations.

Daily standard deviation times sqrt(252) is a conventional annualized volatility estimate. It assumes comparable observation intervals and simplifying stability/dependence assumptions; these are only rough estimates for this tiny sample. Positive and negative deviations contribute equally to variance, so volatility differs from maximum drawdown.

The fifth percentile is an empirical threshold near the lower tail, not a guaranteed loss boundary. With only 39 returns, tail estimates are especially unstable. QuantLab uses linear interpolation between sorted observations.

## 4. Covariance and correlation

Sample covariance = sum((x_i - mean_x)(y_i - mean_y))/(n-1). Positive covariance indicates that the two series tend to move together in the sample. Its magnitude depends on units and scale.

Pearson correlation = covariance/(standard_deviation_x * standard_deviation_y). It is dimensionless and between -1 and +1. -1 means perfect negative linear association; 0 means no linear association (not necessarily independence); +1 means perfect positive linear association. Correlation is undefined if a series has zero variance. Both currency pairs share a USD denominator, which can contribute to co-movement. Correlation does not establish causality and can change with market conditions.

## 5. Time-series dependence

Lag-one correlation measures how returns relate to their preceding return within contiguous intervals. It is a diagnostic, not evidence of predictability. A rolling window only uses the most recent observations, estimating variation over time. We deliberately leave early rolling values blank until the window is full, and reset it across breaks. Later we will turn trailing statistics into features and shift targets forward, retaining strict chronological validation.

## Lab exercise

Run `py -m quantlab.research --out reports/research`. Inspect `summary.json` and `aligned_returns.csv`.

1. How many raw dates exist, how many missing dates, and why do we have one fewer return than observed rates?
2. Calculate the first EUR/USD simple return by hand. Compare it with the CSV.
3. Compare the estimated average returns and sample volatility. Which is more volatile over this excerpt? Can you generalize from two months?
4. Try `--window 5` and `--window 15` in separate output folders. Which rolling measure reacts faster? Which is more noisy?
5. If correlation is +0.8, does this mean the assets move in the same direction 80% of the time? Explain.
6. Interview challenge: how could a missing rate, a stale quote or incorrectly aligned timestamps distort covariance? Why would we avoid training on this sample?

Answers: (1) 42 dates, 2 shared missing, 40 valid rates, 39 returns because a return requires two observations. (2) 1.0309/1.0155 - 1, approximately 1.5165%. (3) Inspect the output; the result is restricted to this small sample. (4) The five-observation window adapts faster but tends to be noisier. (5) No; Pearson correlation describes linear association, not a frequency of simultaneous positive returns. (6) Artificial zeros, horizon mismatch and delayed availability can create misleading relationships; 39 returns cannot credibly support generalizable ML evaluation.
