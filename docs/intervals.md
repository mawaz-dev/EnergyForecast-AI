# Chronological residual-based prediction intervals

Use a strict training → calibration → test split on the synthetic 90-day
dataset. The ridge model is fitted only on the first 720 hours (30 days)
and then frozen. The subsequent 720 calibration hours form 30 disjoint
24-hour forecasts. Each lead (1–24) has its own absolute residual sample.

For target coverage c and n calibration windows, choose the sorted
absolute residual at one-based rank ceil((n+1)*c). Reject designs that
lack enough calibration windows for the rank. At test time each frozen
radius is added/subtracted from its point forecast, clipping the lower
Wh limit to zero. The model may consume newly observed prior-week lag
values at later origins, but is not refitted. The final 720 hours are
used only to measure performance.

```sh
python -m energyforecast interval-study artifacts/demo --train-hours 720 --calibration-hours 720 --horizon 24 --coverage 90 --output artifacts/intervals.json --report artifacts/intervals.md
```

The report includes calibration residual evidence, every prediction and
actual, interval bounds, coverage, miss direction, mean width, point
metrics and Winkler interval score (lower is better; misses penalized
by distance outside the interval). Per-lead evidence exposes variation
that a pooled average hides. [Generated study](interval-results.md).

This is a residual-calibration method inspired by split conformal
prediction, not a guarantee of distribution-free time-series coverage.
Hourly residuals can be dependent, and changing demand can violate
exchangeability. Coverage is measured on later synthetic data and may be
above or below the nominal target; no guarantee is made for real sites.
