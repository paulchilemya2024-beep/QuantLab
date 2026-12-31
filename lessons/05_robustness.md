# Lesson 5: Does a research result survive a different period?

## 1. Replication versus optimization

Version 4 used 2000–2001. Version 5 locks its allocation settings and applies them in a nonoverlapping 2002–2003 historical excerpt, with a fresh 120-interval warm-up. A strategy's result can change because means, covariances and conditions change. If we tune parameters after seeing the second period, it is no longer an independent evaluation of the original rule. Historical replication is not the same as a prospective blind experiment. No execution, carry, or point-in-time availability is verified.

## 2. Factor exposure: why did returns move?

A factor is a common source of variation. In a simple regression r_EUR = alpha + beta*f + epsilon, beta measures sensitivity, alpha is an intercept, and epsilon is the residual. We set f equal to the average GBP/USD and AUD/USD returns, excluding EUR to avoid direct self-inclusion. OLS beta = covariance(r_EUR,f)/variance(f); alpha = mean(r_EUR) - beta*mean(f). For beta=0.8, a factor return 1% higher is associated with a conditional fitted EUR return 0.8 percentage points higher, holding the estimated intercept fixed. This factor is a proxy sharing USD exposure, not a causal model. When we use the realized same-interval factor, the residual is attribution, not a forecast. Fitting alpha and beta on earlier data does not make a contemporaneous factor known in advance.

## 3. Volatility regimes and EWMA

Markets do not have constant risk. A regime is a descriptive classification of observations. Here high volatility means the standard deviation of the most recent 20 completed basket returns exceeds the median of earlier 20-return windows in the preceding 120-return history. The entire window ends strictly before the origin. This is a rule, not an inferred hidden-state model. EWMA (exponentially weighted moving average) updates second moment v_t = lambda*v_(t-1) + (1-lambda)*r_t^2. With lambda=0.94, the latest squared return has 6% weight; the older contributions decay. We initialize with the first 20 completed observations. For a zero-mean normal loss distribution, 95% VaR is 1.645*sqrt(v). Historical VaR has no Gaussian assumption but relies on past data. Both can be wrong after regime change. Count exceedances across evaluation dates; the expected frequency under a calibrated model is 5%, not a certainty. Serial dependence and limited sample sizes complicate inference.

## 4. Bootstrap uncertainty

How variable might the average difference between two strategies be? Compute paired differences d_t = r_strategy,t - r_benchmark,t at exactly the same interval. Resample contiguous blocks of d_t with replacement, wrapping at the end, and compute 252*mean(d_t) for each replicate. This preserves within-block dependence better than shuffling individual observations. We fix block lengths 5, 10, and 20 and keep every result. The 2.5th/97.5th percentiles yield an approximate 95% interval conditional on the path and stationarity assumptions. It is not the probability that a fixed population parameter lies in the interval, does not eliminate data mining, and cannot account for the uncertainty of refitting portfolio models. A confidence interval crossing zero is consistent with either direction; it is not proof that the true difference equals zero.

## 5. Execution uncertainty

Transaction cost per one-way fraction traded c = turnover * bps / 10,000. A slippage proxy makes the bps rate depend on lagged volatility and the square root of turnover: bps = 10 + 5 * volatility_ratio * sqrt(turnover). This is hypothetical and not an empirical liquidity/market-impact model (there are no spread, volume or order-book data). Slippage is the difference between a reference price and a realized execution price. Actual market impact depends on order size relative to liquidity and market conditions; cost sensitivity shows how performance could change, not the cost of a real order. We hold weight paths fixed across scenarios and deduct proxy costs multiplicatively before gross returns.

## Lab exercises

1. If beta=1.3, alpha=0.02% and the contemporaneous factor is -1%, calculate the conditional fitted return. Is this a forecast made before the factor value is observed?
2. With previous daily variance 0.0001, a latest return of -3%, and lambda=0.94, calculate new EWMA variance and volatility.
3. Why resample paired differences rather than each strategy's return series independently? Why use blocks?
4. Run `py -m quantlab.robustness --out reports/robustness`. Compare first and second periods, the daily risk breach counts by regime, and the bootstrap intervals. Can you confidently conclude one rule generalizes?
5. At 50% turnover, volatility ratio=2 and base=10 bps, impact coefficient=5 bps, compute the hypothetical cost fraction and explain why this is not a measured execution cost.

Answers: (1) 0.02%-1.3%=-1.28%; no, the contemporaneous factor is not available before it occurs. (2) 0.94*0.0001+0.06*0.0009=0.000148; volatility about 1.217%. (3) Pairing retains common shocks and blocking retains local temporal dependence. (4) Interpret the actual reported evidence and limitations; one more historical period cannot establish generalization. (5) 0.5*(10+10*sqrt(0.5))/10,000=0.000854 or 0.0854%; quote, liquidity and impact data are missing.
