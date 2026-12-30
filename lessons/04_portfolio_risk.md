# Lesson 4: Portfolio optimization and financial risk

## 1. Portfolio return and weights

A portfolio is a collection of exposures. A weight is the fraction of starting wealth assigned to an exposure. For a fully invested long-only portfolio, w_i >= 0 and sum(w_i) = 1. If two assets return 2% and -1%, a 60/40 portfolio returns 0.6*2% + 0.4*(-1%) = 0.8% before costs. For n assets, return is the dot product w^T r. The expected return is w^T mu, where mu is the estimated vector of asset mean returns. No sample mean is a promised return.

## 2. Covariance matrix and diversification

The sample covariance matrix Sigma contains the variances on its diagonal and pairwise covariances elsewhere. Portfolio variance = w^T Sigma w. For two assets with weights w1, w2, this expands to w1^2*sigma1^2 + w2^2*sigma2^2 + 2*w1*w2*cov(r1,r2). Portfolio volatility is its square root. Example: equally weighted assets with 20% volatility each and zero correlation produce sqrt(.5^2*.20^2 + .5^2*.20^2) = 14.14% volatility. With correlation one, it is 20%. With correlation minus one, equal volatilities cancel in this mathematical ideal. Real correlations change and common exposures remain. All three FX rates in QuantLab share USD exposure.

## 3. Markowitz mean-variance framework

Minimize w^T Sigma w for minimum variance. To balance model-estimated returns and risk, maximize w^T mu - gamma/2 * w^T Sigma w. Gamma is a risk-aversion parameter; higher gamma gives more weight to modeled variance. We fix gamma=5 as an educational experiment, not a recommendation. The mean/variance inputs are estimated from a historical window, uncertainty is high, and the choice of gamma can affect weights. We enumerate long-only weights in 5% increments rather than claiming to solve the continuous optimization problem: three assets, 20 allocation units, C(22,2)=231 combinations. The efficient frontier includes candidates for which no other grid candidate offers higher modeled mean with no greater variance (or lower variance with no worse mean). It is conditional on estimated inputs, not a guaranteed future tradeoff.

## 4. Walk forward rather than optimize against the future

We use the last 120 eligible observation intervals, with the last ending strictly before the allocation origin. Rebalance every 20 evaluation intervals. Compare with exact equal thirds. A portfolio's weights drift when asset returns differ: new weight_i = old weight_i*(1+r_i)/(1+portfolio_return). Ignoring drift silently creates a daily rebalancing strategy. We calculate half the L1 change in weights (one-way turnover) and a 10-bps cost per fraction traded, charging initial acquisition on the full portfolio. These are hypothetical marks and simplified costs; no verified executable quote, FX interest/carry, or terminal liquidation is modeled.

## 5. Value at Risk and Expected Shortfall

Let loss L = -return. A 95% VaR is the 95th percentile of loss, a threshold exceeded roughly 5% of observations under a calibrated model, not a maximum possible loss. Expected Shortfall (ES) is the average of the worst 5% of loss probability mass. We use the empirical inverse-CDF quantile and fractional-tail average; with 120 historical intervals at 95%, ES is based on only six tail observations. Larger positive losses represent worse outcomes. Negative VaR is possible if the estimated loss distribution is mostly negative. VaR does not describe how severe the losses beyond its threshold may be; ES does.

## 6. Monte Carlo and stress testing

Monte Carlo uses pseudo-random scenarios to approximate a distribution. If the joint asset-return distribution is normal, a linear portfolio has mean w^T mu and variance w^T Sigma w, allowing us to simulate portfolio returns directly. We generate 5,000 seeded normal scenarios per rebalance/strategy, then calculate VaR and ES. More scenarios reduce simulation noise but cannot fix incorrect assumptions or estimated parameters. Real financial returns can exhibit fat tails, jumps and changing volatility. Historical simulation uses actual estimated sample returns but cannot represent losses never observed. Stress tests deliberately impose hypothetical shocks such as all three foreign currencies declining 5% against USD, or one declining 10%. They are scenarios, not forecasts or probabilities.

## Exercises

1. Two equally weighted assets have annual volatility 20% each and correlation 0.5. Calculate portfolio volatility.
2. If 95% VaR is $20,000, does that mean greater losses cannot happen? What information does ES add?
3. Why can a minimum-variance portfolio still lose money? Why might estimates of average returns be less stable than estimates of volatility?
4. Run `py -m quantlab.portfolio --out reports/portfolio` and inspect the covariance matrix, initial frontier, rebalance audit and risk forecasts. Compare equal weights, minimum variance and mean-variance utility on the same evaluation dates. Which had lowest realized volatility? Did the modeled minimum variance guarantee that result?
5. Run a new hypothetical sensitivity experiment with `--cost-bps 25 --out reports/portfolio_cost25`. Why do costs change equity without changing estimated target weights? Do not optimize parameters against the same reported test period.
6. Interview: Give two reasons normally distributed Monte Carlo can underestimate market risk. Explain why all USD-quoted currencies can drop simultaneously.

Answers: (1) sqrt(.25*.04+.25*.04+2*.25*.5*.04)=sqrt(.03)=17.32%. (2) No; losses can exceed VaR, ES estimates their severity in the tail. (3) Variance is not return, and historical means are noisy; future regimes can differ. (4) Use the actual output, not the desired outcome. (5) The allocation rule uses only historical means and covariance, not costs; costs are charged afterward. (6) Fat tails, jumps, changing volatility and correlation; a stronger USD can create common exposure losses. This educational experiment does not provide investment allocations or trading instructions.
