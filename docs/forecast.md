# Multi-step baseline forecasts

Predict 1–168 hours immediately after the last available observation.
The forecast receives only a chronological observed prefix; it does not
read future consumption or temperature values.

| Method | History needed | Rule |
|---|---:|---|
| Persistence | 1 hour | Repeat last observed Wh |
| Seasonal 24 | 24 hours | Repeat previous observed day |
| Seasonal 168 | 168 hours | Repeat previous observed week |
| Hour-of-week mean | 168 hours | Average observed matching UTC weekday/hour |

For horizon greater than a daily period, seasonal24 repeats the observed
period instead of peeking into unseen demand. The mean baseline uses
integer nearest Wh with ties upward. All forecast targets include precise
UTC timestamp and positive lead hour.

```sh
python -m energyforecast forecast artifacts/demo --method seasonal168 --horizon 48 --output artifacts/forecast.json
python -m energyforecast forecast artifacts/demo --history-hours 1440 --method seasonal24
```

An optional cutoff allows retrospective forecasts without including later
rows. Default uses the entire verified dataset. Output is in Wh per hour
and includes the originating dataset hash; later evaluation will compare
predictions with actuals only after forecasts are generated.

These are interpretable comparison models, not yet a trained ML model.
They intentionally ignore future weather and cannot predict unmodeled
events, outages or real commercial demand.
