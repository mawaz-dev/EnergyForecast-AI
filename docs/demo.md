# Local reproducible demo

1. Run `python -m energyforecast.demo artifacts/walkthrough`.
2. Run `python -m energyforecast serve artifacts/walkthrough/runs.db`.
3. Open http://127.0.0.1:8765/. Choose the backtest, select ridge weekly,
   and inspect its MAE, actual/forecast lines, and prediction table.
4. Click Next to display later held-out predictions; switch to the interval
   study to inspect coverage and calibrated bounds.
5. Compare `summary.json` and `interval-preview.svg` with the committed
   examples in `docs/media/`. Identical runs generate identical report
   IDs, summaries and SVG charts; SQLite file bytes need not match.

The 90-day dataset uses seed 2026 and is entirely synthetic. The demo
compares five methods using matched 24-hour forecast windows; ridge weekly
has 60.52 Wh MAE for this example. The 90% target interval covers 82.08% of
held-out hours, not 90%; it is not a reliable coverage guarantee.

Optional dashboard capture requires Playwright and a compatible Chromium
installation. After installing them, run:

```sh
python scripts/capture_demo.py artifacts/walkthrough/runs.db artifacts/screenshots
```

This starts an isolated loopback server, checks pagination and interval
display, tests mobile width, then exports desktop and mobile screenshots.
If using a system Chromium, pass its executable with `--chromium`.
The core demo needs no optional browser or plotting libraries.
