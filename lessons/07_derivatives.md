# Lesson 7: Derivatives pricing and options Greeks

## 1. Options and payoffs

A call gives its owner the right, not the obligation, to buy an asset at strike K. A put gives the right to sell. A European option can be exercised at maturity T; an American option can be exercised earlier. A call pays max(S_T-K, 0); a put pays max(K-S_T, 0). Payoff is not profit because the option premium and financing are omitted. An option price is the present value of its uncertain payoff under a pricing model.

## 2. Risk-neutral valuation and Black-Scholes

Under constant annual volatility sigma, continuously compounded rate r, continuous dividend yield q, and geometric Brownian motion, the risk-neutral terminal price is:

    S_T = S_0 exp((r-q-sigma^2/2)T + sigma sqrt(T) Z), Z ~ N(0,1)

Risk-neutral expectation is a pricing device, not a forecast of real-world returns. The European price is exp(-rT) times expected payoff under this measure. Black-Scholes evaluates that integral analytically:

    d1 = [ln(S/K)+(r-q+sigma^2/2)T]/(sigma sqrt(T))
    d2 = d1-sigma sqrt(T)
    C = S exp(-qT) Phi(d1) - K exp(-rT) Phi(d2)
    P = K exp(-rT) Phi(-d2) - S exp(-qT) Phi(-d1)

Phi is the standard normal CDF. Example: hypothetical S=100, K=100, T=1 year, r=5%, sigma=20%, q=0. European call = 10.45058 and put = 5.57353. Put-call parity C-P = S exp(-qT)-K exp(-rT) reconciles both prices. These are not observed premiums.

## 3. Numerical methods

CRR binomial model: divide life into n time steps. Each step multiplies the asset by u=exp(sigma sqrt(dt)) or d=1/u. Risk-neutral up probability p=(exp((r-q)dt)-d)/(u-d). Start with terminal payoff and discount backward. For American exercise take max(continuation, immediate exercise) at every node. Reject invalid probabilities. A recombining tree stores O(n) values and uses O(n^2) operations. European trees converge to analytic prices under matching assumptions; American contracts generally do not have the same closed form.

Monte Carlo: simulate Z, calculate the payoff and discount it. Using both Z and -Z reduces variance for vanilla payoffs. Use independent pair averages to calculate standard error SD/sqrt(pairs), not the number of correlated individual paths. The approximate 95% interval estimate +/- 1.96 SE quantifies sampling uncertainty conditional on the model; it does not capture model misspecification. Typical sampling error decays as 1/sqrt(n). More paths improve precision but not necessarily every individual estimate.

## 4. Greeks and implied volatility

- Delta = derivative of option price with respect to the underlying price.
- Gamma = derivative of delta with respect to underlying price.
- Vega = derivative with respect to volatility, here scaled to a one percentage point increase.
- Theta = derivative with respect to passing calendar time, here per year.
- Rho = derivative with respect to rate, here per one percentage point increase.

Finite differences independently check the analytical derivatives. Greeks are local model sensitivities, not exact predictions for large market movements.

Implied volatility solves the inverse pricing problem: given a European price and the other inputs, find sigma. Bisection uses the monotonic relationship between volatility and price inside the supported domain. No-arbitrage bounds reject impossible prices; prices at bounds or numerically indistinguishable from them cannot identify a reliable unique volatility. This lab round-trips synthetic model prices, not observed market quotes or a real volatility surface.

## 5. Try it

    py -m quantlab.derivatives --out reports/derivatives
    py -m quantlab.derivatives --spot 105 --strike 100 --volatility 0.3 --maturity 0.5 --out reports/scenario
    py -m quantlab.platform run --profile derivatives
    py -m quantlab.platform serve

Select Options pricing in the workbench. The platform profile uses the default contract; standalone CLI accepts hypothetical parameters. Reports include spot sensitivity, numerical convergence and summary. Price units are per unit of the asset, not contract-multiplier adjusted. Rates and volatility are decimals, maturity is years. Expired options and extreme inputs are not supported. Constant volatility, continuous dividends, no transaction costs, no discrete exercise constraints or market calibration make this educational research only.

## 6. Interview practice

1. Why is risk-neutral drift r-q rather than an estimated expected asset return?
2. How can put-call parity validate an options engine?
3. Why is an American put sometimes worth more than a European put?
4. Why is Monte Carlo standard error computed from independent sample units?
5. What happens to implied volatility if the option price violates its bounds?
6. Explain delta versus gamma, and why a local linear approximation can break down.

Exercises: compute the call payoff at terminal prices 80, 100 and 120 with strike 100. Increase volatility from .20 to .30 and rerun the standalone experiment. Explain the price change using convexity. Compare tree error at 50 and 800 steps. Check the Monte Carlo interval against the exact value and explain why occasional misses are expected.
