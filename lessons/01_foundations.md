# Lesson 1: From raw prices to a backtest

## 1. What quantitative researchers do

Quant research asks whether a mathematical hypothesis survives testing. A useful workflow is hypothesis -> data -> feature -> decision rule -> simulation -> evaluation -> falsification. A strategy is not a forecast model, and a simulation is not live trading.

## 2. Prices versus returns

An asset's price is its quoted value. Returns are relative price changes. A rise from 100 to 103 is a simple return of 103/100 - 1 = 3%. A fall from 103 to 100 is about -2.91%, not -3%. Two consecutive 10% returns compound to 1.1 x 1.1 - 1 = 21%.

Log return = ln(P_new/P_old). Log returns add over time, but portfolio equity compounds using simple returns. QuantLab uses simple returns for its wealth accounting.

## 3. Momentum as a testable hypothesis

Our toy signal is close yesterday / close 20 sessions earlier - 1. If positive, the simulated target position is 1; otherwise 0. This is a rules-based baseline, NOT a trained ML model. It asks whether a simple trailing trend has explanatory value; there is no presumption that it does.

Example: a close of 105 versus 100 twenty sessions earlier yields a 5% momentum feature. That is historical information, not a prediction of another 5% gain.

## 4. No look-ahead bias

At yesterday's close we can compute the signal. We cannot pretend to have bought earlier at that same close. Simulate entry at the next open and mark at the following open; no actual broker fills are assumed. `test_future_close_not_used` and `test_future_append_keeps_prefix` verify that future information does not change a previous decision.

## 5. Basis points and costs

1 basis point = 0.01%; 10 bps = 0.1%. Starting with $100, paying 10 bps leaves $99.90. A hypothetical 10% interval gain produces $109.89. Returning to cash costs another 10 bps of current equity. In code, net return = (1 - turnover * cost) * (1 + position * asset_return) - 1. This is a simplified model, not a broker quote.

## 6. Risk and benchmarks

- Total return: final wealth / starting wealth - 1.
- Annualized volatility: sample standard deviation of daily returns times sqrt(252).
- Sharpe ratio: mean daily excess return divided by daily volatility, times sqrt(252). This lab assumes zero risk-free rate; real studies should use suitable rates. Zero volatility makes Sharpe undefined.
- Maximum drawdown: largest decline from a running peak, including initial wealth. A fall from 120 to 90 is a 25% drawdown.
- Exposure: fraction of intervals holding the asset. A lower-volatility cash-heavy strategy is not automatically superior.

Annualization relies on daily sessions and simplifying statistical assumptions. These metrics do not guarantee future results, and one fictional path is insufficient evidence.

## Lab exercises

1. Calculate the total return from 100 -> 110 -> 99. Why isn't it zero?
2. Explain why closing price at session t must not determine the position at the opening of session t.
3. Run one default simulation and another using 25 bps. Compare net return, turnover and drawdown. Explain which changed and why.
4. Try lookbacks of 5, 20 and 60 sessions (these start on different dates). Explain why this is exploration, not proof of the best parameter. How would you compare over a common period?
5. Interview question: What can cause an apparently excellent backtest to fail in production? Discuss look-ahead bias, transaction costs, regime shifts, overfitting and data quality.

### Check your intuition

1. -1%: 1.1 x .9 = .99. 2. The closing price is not available at the opening. 3. Higher costs reduce wealth for any path with trades; turnover remains unchanged because the signal is independent of cost. Return-based volatility and drawdown may change. 4. Parameter tuning on the same data can overfit; reserve chronological evaluation data and compare on identical dates. 5. A real study should explicitly test each risk and document limitations.
