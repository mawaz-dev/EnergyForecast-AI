"""Optional Playwright capture of the actual local dashboard; no external sites."""
import argparse
from pathlib import Path
import subprocess
import sqlite3
from contextlib import closing
import sys
from urllib.request import urlopen
from time import sleep

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database")
    parser.add_argument("output")
    parser.add_argument("--chromium", help="Optional installed Chromium executable")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(Path(args.database).resolve().as_uri()+"?mode=ro", uri=True)) as db:
        ids = db.execute("SELECT kind,id FROM experiments ORDER BY id").fetchall()
    runs = dict(ids)
    if not {"backtest", "interval"} <= runs.keys():
        raise ValueError("Demo requires both experiment types")
    proc = subprocess.Popen([sys.executable, "-m", "energyforecast", "serve", args.database, "--port", str(args.port)])
    try:
        base = f"http://127.0.0.1:{args.port}"
        for _ in range(50):
            try:
                with urlopen(base+"/api/health", timeout=.5) as response:
                    if response.status == 200:
                        break
            except OSError:
                sleep(.1)
        else:
            raise RuntimeError("Demo server did not start")
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=args.chromium)
            page = browser.new_page(viewport={"width": 1200, "height": 850}, device_scale_factor=1)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base)
            page.locator("#results").wait_for(state="visible")
            page.locator("#run").select_option(runs["backtest"])
            page.locator("#results").wait_for(state="visible")
            page.locator("#method").select_option("ridge_weekly")
            page.wait_for_function("document.getElementById('status').textContent === ''")
            assert page.locator("#rows tr").count() == 100
            assert "ridge_weekly" == page.locator("#method").input_value()
            page.screenshot(path=str(out/"dashboard.png"))
            page.locator("#next").click()
            page.wait_for_function("document.getElementById('page').textContent.startsWith('101')")
            page.screenshot(path=str(out/"prediction-page.png"))
            page.locator("#run").select_option(runs["interval"])
            page.locator("#results").wait_for(state="visible")
            assert page.locator("#interval-key").is_visible()
            assert "Observed coverage" in page.locator("#metrics").inner_text()
            page.screenshot(path=str(out/"interval-dashboard.png"))
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_function("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(out/"mobile-dashboard.png"))
            assert not errors, errors
            browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


if __name__ == "__main__":
    main()
