# Lesson 3: Financial machine learning

## 1. Define a feature and a target

A feature is an observed quantity used to make a prediction. A target is the future outcome we try to predict. At observation t, the next return is P(t+1)/P(t)-1. Our six features include EUR/USD and GBP/USD's last observed return, trailing five-return mean and trailing five-return volatility. All features come from t or earlier. The next observation's return is the regression label; whether it is strictly positive is the binary classification label. Zero belongs to the non-positive class.

The Fed observations do not establish contemporaneous release availability or fill prices. This experiment is retrospective forecasting research, not an executable strategy. Real trading research must verify timestamps, publication delays, transaction costs and price availability.

## 2. Linear regression and ridge

Predict y_hat = b + w1*x1 + ... + wp*xp. Linear regression chooses weights that minimize squared prediction error. Ridge adds a penalty proportional to sum(w_j^2), shrinking unstable coefficients. The intercept is not penalized. We standardize each feature using only the training mean and standard deviation, then optimize half mean squared error plus half the L2 penalty via gradient descent. Larger penalty means stronger shrinkage; the chosen penalty is fixed at 0.1. A constant training feature is divided by 1 instead of 0. Feature scales are not fitted on test data.

## 3. Logistic regression

The sigmoid function, 1/(1+exp(-z)), maps a linear score to a probability from zero to one. We fit weights by minimizing average binary cross-entropy plus L2 penalty. Probability greater than or equal to 0.5 is called positive for accuracy reporting. This threshold is a descriptive classification rule, not a trading decision.

## 4. Why chronological splits matter

Random train/test splits can train on the future. In an expanding-window study, train on history, forecast the next block, move forward and refit. At every fold we exclude any training label whose end date is equal to or later than the first forecast date. This conservative boundary prevents a forward target from overlapping the forecast origin. Earlier test observations may enter later training windows after their outcomes are known. Parameters are fixed; there is no independent external holdout or claim of unbiased hyperparameter optimization. Future work should reserve a separate untouched period and add publication-aware timestamps.

## 5. Evaluate against appropriate baselines

Markets are difficult to forecast. The zero-return forecast requires no model. Historical mean is estimated on training rows. The prior positive-class frequency is a probabilistic baseline. Compare learned models on exactly the same forecast dates.

- RMSE = sqrt(mean((actual - forecast)^2)); MAE = mean(abs(actual-forecast)). Lower is better, both in return units.
- Relative squared-error skill = 1 - model SSE / zero-forecast SSE. Negative means worse than the zero forecast. This is not conventional centered R-squared.
- Accuracy measures correct binary classifications at a chosen threshold. An imbalanced class can make accuracy misleading.
- Brier score = mean((probability - outcome)^2). Lower is better. It assesses probabilistic forecasts, not just direction.
- Log loss penalizes confidently wrong probability forecasts. Lower is better.

XGBoost builds a series of shallow trees to model nonlinear relationships. The optional experiment uses a fixed configuration and the same fold boundaries, not a tuned competition. A more complex model can overfit noise. Do not infer profitability from forecast metrics.

## Exercises

1. A model predicts 0.2% and the next return is -0.1%. Compute the absolute error and squared error in decimal units.
2. If a classifier assigns probability 0.8 and the actual direction is non-positive, calculate its Brier contribution.
3. Why would fitting a scaler on all data before splitting constitute leakage?
4. Read `reports/ml/summary.json`. Which regression minimizes RMSE? Does it outperform zero? Which probability forecast minimizes Brier score?
5. Inspect the fold audit dates and explain why the last training label is strictly before the first forecast origin.
6. Interview: Why might a model beating the zero forecast on this specific period still fail on a new market regime?

Answers: (1) 0.003 absolute and 0.000009 squared; (2) (0.8 - 0)^2 = 0.64; (3) Future distribution statistics would influence training inputs; (4) use the actual report, not a desired result; (5) forward labels need time to become known; (6) regime shifts, sampling uncertainty, omitted dynamics, selection bias and costs can all invalidate generalization.
