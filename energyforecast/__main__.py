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
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            result = export_dataset(args.directory, args.seed, args.days)
        else:
            result, _ = read_verified(args.directory)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
