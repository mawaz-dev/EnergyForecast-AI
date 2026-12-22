# Generated learned-model comparison

Initial observed history: 1440 hours.
Forecast horizon: 24 hours; 30 disjoint origins; 720 held-out hours per method.

| Method | MAE (Wh) | RMSE (Wh) | Bias (Wh) | WAPE (%) |
|---|---:|---:|---:|---:|
| ridge_weekly | 60.518 | 74.654 | -13.754 | 3.963 |
| seasonal168 | 65.997 | 81.094 | -14.414 | 4.322 |
| hour_of_week_mean | 80.989 | 102.738 | -38.222 | 5.304 |
| seasonal24 | 84.508 | 107.858 | -1.342 | 5.535 |
| persistence | 532.289 | 642.278 | -423.556 | 34.860 |

Positive bias means overprediction. Results are descriptive for the verified synthetic dataset only.
