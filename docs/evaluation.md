# Chronological baseline evaluation

Run the example on the 90-day seed-2026 dataset:

```sh
python -m energyforecast backtest artifacts/demo --initial-hours 1440 --horizon 24 --output artifacts/backtest.json --report artifacts/backtest.md
```

There are 60 days of initial history followed by 30 forecast origins and
720 distinct held-out target hours per method. The history expands after
each observed block. Every method forecasts exactly the same hours at
each origin using only past observations. Stride is at least the horizon
to avoid double-counting target hours. The default cutoff is two-thirds of
the dataset (rounded down to a whole day) subject to minimum history.

The JSON records all predicted and actual values, lead hours, observed
cutoffs, per-lead and pooled scores, and verified dataset digest. MAE and
RMSE are reported in Wh; bias is predicted minus actual. WAPE is total
absolute error over total actual energy, undefined for all-zero actuals.
MAPE excludes zero-actual hours and reports its denominator. Pooled metrics
are computed directly from individual prediction errors, not averaged
fold scores. Ranking is descriptive by MAE, with method-name tie breaks.

[Generated baseline results](baseline-results.md) are verified by CI against
the same seed, date range and forecast design. These synthetic experiments
do not establish real-world forecasting accuracy or energy savings.
