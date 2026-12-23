"""Build a deterministic synthetic analytics demo in a fresh directory."""
import argparse
from pathlib import Path

from energyforecast.dataset import canonical, export_dataset
from energyforecast.store import get_run, record
from energyforecast.visual import interval_svg


def build(directory):
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=False)
    data, db = root/"dataset", root/"runs.db"
    manifest = export_dataset(data, seed=2026, days=90)
    backtest_id = record(db, data)
    interval_id = record(db, data, "interval")
    backtest = get_run(db, backtest_id)["report"]
    interval = get_run(db, interval_id)["report"]
    summary = {"synthetic_only": True, "dataset_sha256": manifest["files"]["observations.csv"]["sha256"],
               "backtest_id": backtest_id, "interval_id": interval_id,
               "rank_by_mae": backtest["rank_by_mae"],
               "mae_wh": {m: backtest["methods"][m]["overall"]["mae_wh"] for m in backtest["rank_by_mae"]},
               "nominal_coverage_percent": interval["nominal_coverage_percent"],
               "observed_coverage_percent": interval["overall"]["coverage_percent"]}
    (root/"summary.json").write_bytes(canonical(summary))
    (root/"interval-preview.svg").write_text(interval_svg(interval), encoding="utf-8", newline="\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    args = parser.parse_args()
    print(canonical(build(args.directory)).decode(), end="")
