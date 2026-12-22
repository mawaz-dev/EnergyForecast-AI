import argparse
import json

from energyforecast.dataset import export_dataset, read_verified


def main(argv=None):
    parser = argparse.ArgumentParser(description="EnergyForecast synthetic research")
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="Create a fresh synthetic hourly dataset")
    generate.add_argument("directory")
    generate.add_argument("--seed", type=int, default=2026)
    generate.add_argument("--days", type=int, default=90)
    verify = commands.add_parser("verify", help="Replay and verify a synthetic dataset")
    verify.add_argument("directory")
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
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            result = export_dataset(args.directory, args.seed, args.days)
        elif args.command == "verify":
            result, _ = read_verified(args.directory)
        elif args.command == "backtest":
            from pathlib import Path
            from energyforecast.dataset import canonical
            from energyforecast.evaluation import backtest, markdown
            manifest, rows = read_verified(args.directory)
            result = backtest(rows, args.initial_hours, args.horizon, args.stride, args.methods)
            result["synthetic_only"] = True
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
            manifest, rows = read_verified(args.directory)
            cutoff = len(rows) if args.history_hours is None else args.history_hours
            result = forecast_prefix(rows, cutoff, args.horizon, args.method)
            result["synthetic_only"] = True
            result["dataset_sha256"] = manifest["files"]["observations.csv"]["sha256"]
            if args.output:
                with Path(args.output).open("xb") as stream:
                    stream.write(canonical(result))
        print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
