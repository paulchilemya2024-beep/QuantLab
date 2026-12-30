# v0.3: Reproducible financial ML experiment

**Question:** Do six trailing features from USD-quoted euro and pound rates improve next-observation EUR/USD forecasts over simple baselines?

Run `py -m quantlab.ml --out reports/ml`. Source: [Federal Reserve H.10](SOURCES.md), January 3, 2000 through December 31, 2001. There are 521 dates, 19 shared missing observations, 501 aligned returns, and 496 feature/target pairs. The initial training set has 160 eligible labels; an additional boundary row is purged because its label is not strictly earlier than the first prediction origin. Expanding windows refit every 20 eligible predictions with fixed parameters. 17 folds yield 335 forecasts, assessed on the same dates for every model. First origin: 2000-08-28; last label: 2001-12-31. Every fold's training labels finish before its first forecast origin.

## Regression

| Model | RMSE (percentage points of return) | MAE (percentage points) | Squared-error skill vs zero |
|---|---:|---:|---:|
| Zero | 0.71175 | 0.55659 | 0.00000 |
| Historical mean | 0.71452 | 0.55620 | -0.00779 |
| Ridge (gradient descent approximation) | 0.72111 | 0.56268 | -0.02647 |

The zero forecast achieves the lowest RMSE. Ridge has approximately 2.65% greater sum of squared errors than the zero forecast. The historical average marginally improves MAE, not RMSE. There is no demonstrated incremental forecast value for ridge on this sample.

## Classification

| Probability model | Accuracy | Brier score | Log loss |
|---|---:|---:|---:|
| Historical positive frequency | 52.24% | 0.25088 | 0.69496 |
| Logistic regression | 50.15% | 0.25412 | 0.70162 |

47.76% of evaluated returns are positive. Logistic regression does not improve over the training-window prior on these metrics. The small differences have no established statistical significance. XGBoost is optional and configured in CI; it was not available for the local experiment, and no XGBoost results are claimed here.

## Limits and verification

22 automated tests passed locally on Python 3.14. The original 42-row sample matches the corresponding extended-source rows. This is a retrospective forecast comparison, not an executable trading strategy; quote publication timestamps and trading costs are not modeled. Two historical years cannot establish robust generalization, and the study has no untouched external holdout. Future research should add independent periods, more relevant features, timestamp validation, and uncertainty intervals without tuning on the reported evaluation dates.
