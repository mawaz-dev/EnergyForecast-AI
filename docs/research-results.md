# Matched multi-seed research study

Seeds: 2026, 2027, 2028; 90 days per seed; 1440 initial observed hours.

Pooled error is calculated across all matched test observations, separately per horizon. The seed MAE range describes variation, not a confidence interval. Wins/ties/losses compare each disjoint origin with seasonal168 on identical targets.

## 24-hour forecasts

| Method | Pooled MAE (Wh) | RMSE (Wh) | Seed MAE range (Wh) | Paired wins/ties/losses |
|---|---:|---:|---:|---:|
| ridge_weekly | 60.882 | 75.277 | 60.518–61.424 | 69/0/21 |
| seasonal168 | 66.782 | 82.512 | 65.997–67.785 | 0/90/0 |
| hour_of_week_mean | 79.493 | 101.286 | 78.346–80.989 | 16/0/74 |
| seasonal24 | 84.699 | 108.254 | 82.757–86.832 | 32/0/58 |
| persistence | 531.253 | 642.679 | 528.036–533.435 | 0/0/90 |

## 48-hour forecasts

| Method | Pooled MAE (Wh) | RMSE (Wh) | Seed MAE range (Wh) | Paired wins/ties/losses |
|---|---:|---:|---:|---:|
| ridge_weekly | 61.091 | 75.618 | 60.676–61.689 | 37/0/8 |
| seasonal168 | 66.782 | 82.512 | 65.997–67.785 | 0/45/0 |
| hour_of_week_mean | 79.493 | 101.286 | 78.346–80.989 | 8/0/37 |
| seasonal24 | 92.679 | 116.937 | 91.086–93.893 | 6/0/39 |
| persistence | 528.662 | 638.660 | 523.725–531.862 | 0/0/45 |

These are descriptive results on fictional data produced by the same generator. The seeds do not represent independent real sites, and temporal dependence prevents interpreting window wins as independent trials. No real-world performance guarantee.
