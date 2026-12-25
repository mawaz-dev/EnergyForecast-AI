# Source release 1.0.0

This is a local, synthetic-data research prototype, not an operational
energy management system. Requirements: Python 3.12, optionally a C++17
compiler for the native benchmark, Docker for the isolated deployment, and
Playwright/Chromium for browser recording.

## Build and verify

```sh
python -m unittest discover -s tests -v
python -m energyforecast.release build --output dist/EnergyForecast-AI-1.0.0.zip
python -m energyforecast.release verify dist/EnergyForecast-AI-1.0.0.zip
python -m zipfile -e dist/EnergyForecast-AI-1.0.0.zip artifacts/unpacked
cd artifacts/unpacked
python -m unittest discover -s tests -v
python -m energyforecast.demo artifacts/demo
python -m energyforecast serve artifacts/demo/runs.db
```

The archive uses a fixed timestamp, file mode, ordering, explicit source
directories and an exact SHA-256 inventory. Identical inputs and Python/zlib
versions produce identical bytes. Generated datasets, database files,
caches, secrets and unrelated directories are not included. Verification
checks the safe inventory, limits, hashes and local Markdown links. It
checks internal integrity, not authenticity or third-party signatures.
Download the audited source ZIP from the **Source release and browser
audit** workflow's `EnergyForecast-AI-source-release` artifact on
[GitHub Actions](https://github.com/mawaz-dev/EnergyForecast-AI/actions).

## Actual dashboard evidence

The same workflow launches the synthetic demonstration, verifies the live
dashboard and captures desktop, paginated evidence, interval and mobile
screenshots plus a WebM browser walkthrough. The
`EnergyForecast-AI-live-dashboard-media` artifact contains the captures:
no mockups or external meter data are used. To reproduce locally:

```sh
python -m pip install playwright==1.51.0
python -m playwright install chromium
python -m energyforecast.demo artifacts/walkthrough
python scripts/capture_demo.py artifacts/walkthrough/runs.db artifacts/media --video
```

See [the underlying demo](demo.md), [measured research results](research-results.md)
and [the deployment guide](container.md). The video has no audio and the
program does not need browser dependencies to forecast or serve the API.
