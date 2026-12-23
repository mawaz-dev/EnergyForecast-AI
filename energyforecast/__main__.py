import argparse
import json
import sqlite3

from energyforecast.dataset import export_dataset
from energyforecast.external import import_csv, read_dataset


def main(argv=None):
    parser = argparse.ArgumentParser(description="EnergyForecast research prototype")
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="Create a fresh synthetic hourly dataset")
    generate.add_argument("directory")
    generate.add_argument("--seed", type=int, default=2026)
    generate.add_argument("--days", type=int, default=90)
    verify = commands.add_parser("verify", help="Verify a synthetic or imported dataset")
    verify.add_argument("directory")
    imported = commands.add_parser("import-csv", help="Validate external hourly CSV without asserting authenticity")
    imported.add_argument("csv")
    imported.add_argument("directory")
    imported.add_argument("--source", required=True)
    from energyforecast.forecast import ALL_METHODS, METHODS, forecast_prefix
    predict = commands.add_parser("forecast", help="Forecast future hours from an observed prefix")
    predict.add_argument("directory")
    predict.add_argument("--history-hours", type=int, help="Optional cutoff; defaults to all observed rows")
    predict.add_argument("--horizon", type=int, default=24)
    predict.add_argument("--method", choices=ALL_METHODS, default="seasonal168")
    predict.add_argument("--output", help="Write result to a new JSON file")
    evaluate = commands.add_parser("backtest", help="Compare forecasting methods on chronological held-out windows")
    evaluate.add_argument("directory")
    evaluate.add_argument("--initial-hours", type=int)
    evaluate.add_argument("--horizon", type=int, default=24)
    evaluate.add_argument("--stride", type=int)
    evaluate.add_argument("--methods", choices=ALL_METHODS, nargs="+", default=list(METHODS))
    evaluate.add_argument("--output", help="Write full evidence to a fresh JSON file")
    evaluate.add_argument("--report", help="Write summary to a fresh Markdown file")
    train = commands.add_parser("train-model", help="Fit and serialize a verified ridge model")
    train.add_argument("directory")
    train.add_argument("model", help="Fresh model JSON file")
    train.add_argument("--history-hours", type=int)
    train.add_argument("--alpha", type=float, default=0.1)
    reuse = commands.add_parser("predict-model", help="Reuse a matching serialized model")
    reuse.add_argument("directory")
    reuse.add_argument("model")
    reuse.add_argument("--history-hours", type=int)
    reuse.add_argument("--horizon", type=int, default=24)
    reuse.add_argument("--output", help="Write result to a fresh JSON file")
    interval = commands.add_parser("interval-study", help="Calibrate and evaluate forecast intervals chronologically")
    interval.add_argument("directory")
    interval.add_argument("--train-hours", type=int, default=720)
    interval.add_argument("--calibration-hours", type=int, default=720)
    interval.add_argument("--horizon", type=int, default=24)
    interval.add_argument("--coverage", type=int, default=90)
    interval.add_argument("--output", help="Write evidence to a fresh JSON file")
    interval.add_argument("--report", help="Write summary to a fresh Markdown file")
    stored = commands.add_parser("record", help="Generate and save a verified experiment to SQLite")
    stored.add_argument("directory")
    stored.add_argument("database")
    stored.add_argument("--kind", choices=("backtest", "interval"), default="backtest")
    stored.add_argument("--initial-hours", type=int, default=1440)
    stored.add_argument("--horizon", type=int, default=24)
    stored.add_argument("--train-hours", type=int, default=720)
    stored.add_argument("--calibration-hours", type=int, default=720)
    stored.add_argument("--coverage", type=int, default=90)
    runs = commands.add_parser("runs", help="List saved experiments")
    runs.add_argument("database")
    runs.add_argument("--limit", type=int, default=50)
    runs.add_argument("--offset", type=int, default=0)
    api = commands.add_parser("serve", help="Serve read-only analytics on loopback")
    api.add_argument("database")
    api.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            result = export_dataset(args.directory, args.seed, args.days)
        elif args.command == "import-csv":
            result = import_csv(args.csv, args.directory, args.source)
        elif args.command == "serve":
            from energyforecast.api import serve
            serve(args.database, args.port)
            return
        elif args.command == "record":
            from energyforecast.store import record
            result = {"id": record(args.database, args.directory, args.kind,
                                   initial_hours=args.initial_hours, horizon=args.horizon,
                                   train_hours=args.train_hours, calibration_hours=args.calibration_hours,
                                   coverage=args.coverage)}
        elif args.command == "runs":
            from energyforecast.store import list_runs
            result = list_runs(args.database, args.limit, args.offset)
        elif args.command == "verify":
            result, _ = read_dataset(args.directory)
        elif args.command in ("train-model", "predict-model"):
            from pathlib import Path
            from energyforecast.dataset import canonical
            from energyforecast.learned import fit, predict
            from energyforecast.model_io import read_model, write_model
            manifest, rows = read_dataset(args.directory)
            cutoff = len(rows) if args.history_hours is None else args.history_hours
            if not 1 <= cutoff <= len(rows):
                raise ValueError("History hours must select a non-empty observed prefix")
            if args.command == "train-model":
                result = write_model(args.model, fit(rows[:cutoff], args.alpha))
            else:
                model, digest = read_model(args.model)
                result = predict(model, rows[:cutoff], args.horizon)
                result["model_sha256"] = digest
                result["synthetic_only"] = manifest["synthetic_only"]
                result["provenance"] = manifest.get("provenance", "synthetic_seed_replay")
                result["dataset_sha256"] = manifest["files"]["observations.csv"]["sha256"]
                if args.output:
                    with Path(args.output).open("xb") as stream:
                        stream.write(canonical(result))
        elif args.command == "interval-study":
            from pathlib import Path
            from energyforecast.dataset import canonical
            from energyforecast.intervals import interval_study, markdown
            manifest, rows = read_dataset(args.directory)
            result = interval_study(rows, args.train_hours, args.calibration_hours, args.horizon, args.coverage)
            result["synthetic_only"] = manifest["synthetic_only"]
            result["provenance"] = manifest.get("provenance", "synthetic_seed_replay")
            result["dataset_sha256"] = manifest["files"]["observations.csv"]["sha256"]
            if args.output:
                with Path(args.output).open("xb") as stream:
                    stream.write(canonical(result))
            if args.report:
                with Path(args.report).open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(markdown(result))
        elif args.command == "backtest":
            from pathlib import Path
            from energyforecast.dataset import canonical
            from energyforecast.evaluation import backtest, markdown
            manifest, rows = read_dataset(args.directory)
            result = backtest(rows, args.initial_hours, args.horizon, args.stride, args.methods)
            result["synthetic_only"] = manifest["synthetic_only"]
            result["provenance"] = manifest.get("provenance", "synthetic_seed_replay")
            result["dataset_sha256"] = manifest["files"]["observations.csv"]["sha256"]
            if args.output:
                with Path(args.output).open("xb") as stream:
                    stream.write(canonical(result))
            if args.report:
                with Path(args.report).open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(markdown(result))
        else:
            from pathlib import Path
            from energyforecast.dataset import canonical
            manifest, rows = read_dataset(args.directory)
            cutoff = len(rows) if args.history_hours is None else args.history_hours
            result = forecast_prefix(rows, cutoff, args.horizon, args.method)
            result["synthetic_only"] = manifest["synthetic_only"]
            result["provenance"] = manifest.get("provenance", "synthetic_seed_replay")
            result["dataset_sha256"] = manifest["files"]["observations.csv"]["sha256"]
            if args.output:
                with Path(args.output).open("xb") as stream:
                    stream.write(canonical(result))
        print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
