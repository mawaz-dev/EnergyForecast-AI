# Development progress

- Patch 01: deterministic hourly synthetic demand, explicit units, canonical CSV/manifest, byte-level seed replay, CLI and integrity tests.
- Patch 02: four history-only forecasting baselines, bounded multi-step horizons, explicit origin timestamps, JSON CLI, and no-future-leakage tests.
- Patch 03: rolling-origin backtesting, disjoint holdout windows, matched evidence, pooled and lead-specific MAE/RMSE/bias/percentage metrics, measured report and reproducibility CI.
- Patch 04: deterministic learned ridge regression, observed weekly lag and calendar features, chronological matched evaluation, provenance and leakage tests.
- Patch 05: canonical versioned model JSON, feature and unit contract, digest and training prefix validation, safe loader, train/predict CLI and exact round-trip tests.
- Next: residual analysis and forecast intervals.
