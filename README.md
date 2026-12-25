# EnergyForecast AI

Research prototype for energy consumption forecasting and analytics using reproducible synthetic hourly demand data.

## Roadmap

1. Reproducible hourly dataset and integrity validation.
2. Multi-step baseline forecasting.
3. Chronological backtesting and forecast metrics.
4. Learned regularized demand model.
5. Feature and model serialization.
6. Residual analysis and forecast intervals.
7. Validated external CSV import.
8. SQLite forecast experiment storage.
9. Read-only analytics API.
10. Responsive interactive dashboard.
11. Native C++ performance benchmark.
12. Reproducible demo and visual media.
13. Local container deployment.
14. Matched research study.
15. Audited source distribution.

## Patch 01 — Reproducible hourly data

Python 3.12; no third-party dependencies for the core.

```sh
python -m energyforecast generate artifacts/demo --seed 2026 --days 90
python -m energyforecast verify artifacts/demo
python -m unittest discover -s tests -v
```

The generator creates timestamped synthetic energy consumption and
temperature observations, with an exact SHA-256 manifest and deterministic
replay validation. The site and load patterns are entirely fictional.
See [dataset contract and units](docs/dataset.md).

## Patch 02 — Multi-step baseline forecasting

```sh
python -m energyforecast forecast artifacts/demo --method seasonal168 --horizon 48 --output artifacts/forecast.json
```

Forecast using persistence, daily/weekly seasonal repetition or the
historical hour-of-week mean. Each prediction uses only observations
available at the forecast origin. [Forecast methodology](docs/forecast.md).

## Patch 03 — Chronological backtesting

```sh
python -m energyforecast backtest artifacts/demo --initial-hours 1440 --horizon 24 --output artifacts/backtest.json --report artifacts/backtest.md
```

Evaluate four predictors on matched, disjoint held-out target windows.
Compare MAE, RMSE, bias, WAPE and MAPE, with prediction-level evidence
and per-lead scores. [Methodology](docs/evaluation.md) ·
[Measured synthetic baseline results](docs/baseline-results.md).

## Patch 04 — Learned weekly-lag ridge model

```sh
python -m energyforecast forecast artifacts/demo --method ridge_weekly --horizon 48
```

Fit a regularized regression model from past-only calendar, trend and
weekly-lag features. Compare it with the four existing baselines on matched
held-out windows. [Model methodology](docs/learned.md) ·
[Measured comparison](docs/learned-results.md).

## Patch 05 — Portable model serialization

```sh
python -m energyforecast train-model artifacts/demo artifacts/ridge.json --history-hours 1440
python -m energyforecast predict-model artifacts/demo artifacts/ridge.json --history-hours 1440 --horizon 24
```

A bounded, versioned JSON model stores exact feature order, coefficients,
units and training provenance with SHA-256 verification. No executable
deserialization. [Serialization and reuse guide](docs/model-io.md).

## Patch 06 — Residual analysis and forecast intervals

```sh
python -m energyforecast interval-study artifacts/demo --coverage 90 --output artifacts/intervals.json --report artifacts/intervals.md
```

Freeze a trained model, calibrate lead-specific absolute residual radii
on a separate period, then report observed test interval coverage,
width, point error and interval score. [Methodology](docs/intervals.md) ·
[Measured coverage](docs/interval-results.md).

## Patch 07 — Validated external CSV import

```sh
python -m energyforecast import-csv meter.csv artifacts/meter --source "Lab meter export"
python -m energyforecast verify artifacts/meter
python -m energyforecast forecast artifacts/meter --method seasonal168
```

Import contiguous UTC hourly readings with exact units, numeric bounds and
content-integrity verification. Imported data is explicitly **unverified
external provenance**; a checksum is not proof of authenticity.
[CSV contract](docs/external-import.md).

## Patch 08 — SQLite experiment storage

```sh
python -m energyforecast record artifacts/demo artifacts/runs.db
python -m energyforecast record artifacts/demo artifacts/runs.db --kind interval
python -m energyforecast runs artifacts/runs.db
```

The database stores reproducible evidence, provenance and an immutable
content-derived run ID. Repeating an identical experiment does not add
duplicate rows. [Storage contract](docs/storage.md).

## Patch 09 — Local read-only analytics API

```sh
python -m energyforecast serve artifacts/runs.db --port 8765
curl http://127.0.0.1:8765/api/runs
```

Browse saved run summaries and bounded prediction pages on loopback.
[API endpoints](docs/api.md).

## Patch 10 — Interactive dashboard

With the local server running, open **http://127.0.0.1:8765/**.
Choose an experiment and method, examine full-run error metrics and
page through held-out predictions with actual/forecast lines and interval
bands. The dashboard uses plain HTML, CSS and JavaScript with no CDN.

## Patch 11 — Native C++ metric benchmark

```sh
g++ -std=c++17 -O2 -Wall -Wextra native/metrics.cpp -o artifacts/metrics
python -m energyforecast.benchmark artifacts/metrics artifacts/demo --repeats 500
```

Compare Python and C++ sufficient-statistics kernels using identical
held-out synthetic observations. Exact integer parity is checked before
reporting kernel timings. These are local timings, not end-to-end speedups.
[Benchmark method](docs/benchmark.md).

## Patch 12 — Reproducible demo and visual evidence

```sh
python -m energyforecast.demo artifacts/walkthrough
python -m energyforecast serve artifacts/walkthrough/runs.db
```

Open http://127.0.0.1:8765/ to compare the two synthetic experiments.

![Actual and predicted synthetic hourly demand with calibrated forecast intervals](docs/media/interval-preview.svg)

The image is generated from the first 24 held-out hours of the saved interval
experiment, not illustrative mock data. The [example summary](docs/media/demo-summary.json)
and [walkthrough](docs/demo.md) document reproducibility, screenshots and limitations.

## Patch 13 — Isolated local container deployment

```sh
docker build -t energyforecast:local .
docker run --rm --read-only --cap-drop ALL --security-opt no-new-privileges -p 127.0.0.1:8765:8765 energyforecast:local
```

The non-root, read-only demo image includes both reproducible synthetic
experiments and an HTTP health check. Open http://127.0.0.1:8765/.
[Deployment and smoke-test guide](docs/container.md).

## Patch 14 — Matched multi-seed research evaluation

```sh
python -m energyforecast.study --output artifacts/study.json --report artifacts/study.md
```

Compare the five forecasting methods for 24- and 48-hour horizons across
three deterministic synthetic replicates. Each horizon uses identical
held-out hours across methods, with paired window comparisons against the
weekly seasonal reference. [Study methodology](docs/research.md) ·
[Measured results](docs/research-results.md).

## Patch 15 — Audited source distribution

```sh
python -m energyforecast.release build --output dist/EnergyForecast-AI-1.0.0.zip
python -m energyforecast.release verify dist/EnergyForecast-AI-1.0.0.zip
```

The reproducible archive contains source, tests, documentation, local
deployment configuration and a per-file SHA-256 manifest. CI tests the
extracted source and captures the running dashboard with Chromium.
[Source release and walkthrough guide](docs/release.md).
