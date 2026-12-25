# Matched research evaluation

Run the command in the README using Python 3.12. The default study uses
seeds 2026, 2027 and 2028. All series contain 2,160 fictional hourly readings,
with 1,440 initial observed hours. Both 24- and 48-hour forecast schedules
cover exactly the remaining 720 hours per seed without overlap. The ridge
model is refit only with data observed before each origin, as in Patch 04.
No horizon is mixed with another in pooled scoring.

The JSON retains each seed's dataset digest, per-method metrics and paired
window counts. The pooled MAE and RMSE use all actual/prediction pairs, not
averages of rounded seed scores. A window win means strictly lower summed
absolute error than seasonal168; a tie is equality, and a loss is higher
error. Counts are descriptive: windows are temporally dependent. Seed MAE
ranges are not uncertainty estimates. The seeds vary generator noise, not
real sites, climates, or consumption patterns. The study does not select
hyperparameters from test results or validate operational performance.

To vary seeds and horizons, pass `--seeds 4 5 6 --horizons 12 24`.
All horizons must divide the complete held-out span. CI regenerates the
published report and stores machine-readable results.
