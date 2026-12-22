# Learned weekly-lag ridge model

The standard-library implementation minimizes squared target residuals plus
L2 penalty (alpha 0.1 by default) on all coefficients except the intercept.
Features: trend in elapsed weeks, observed energy from 168 hours earlier,
UTC hour indicators, weekend indicator and weekend/hour interactions.
Inputs and regression targets use kWh internally; predictions are rounded
to non-negative integer Wh. Training uses 336–8760 contiguous hours and
targets only after the first 168-hour lag. Cholesky solves the regularized
normal equations; coefficients are deterministically rounded to 12 decimals.

A forecast of 1–168 hours uses weekly lag values already observed at the
origin: it never substitutes future actuals or future weather. The digest
covers the timestamp and demand training prefix. A later origin can reuse
the model if the original prefix is unchanged. Default CLI forecasting
re-fits on the supplied observed prefix.

```sh
python -m energyforecast forecast artifacts/demo --method ridge_weekly --horizon 48
python -m energyforecast backtest artifacts/demo --initial-hours 1440 --horizon 24 --methods persistence seasonal24 seasonal168 hour_of_week_mean ridge_weekly --output artifacts/learned-backtest.json --report artifacts/learned-backtest.md
```

The matched comparison uses the same 720 held-out synthetic hours as Patch 03.
[Measured comparison](learned-results.md). The fixed penalty was not
hyperparameter-tuned on the holdout. No future temperature is used; the
experiment is not a real utility-demand benchmark or a savings estimate.
