"""Matched forecast evaluation across independently seeded synthetic replicates."""
import argparse
from pathlib import Path

from energyforecast.dataset import canonical, dataset_bytes, observations, validate_parameters
from energyforecast.evaluation import backtest, score_rows
from energyforecast.forecast import ALL_METHODS, MAX_HORIZON, MIN_HISTORY

BASELINE = "seasonal168"
DEFAULT_SEEDS = (2026, 2027, 2028)
DEFAULT_HORIZONS = (24, 48)


def match_key(row):
    return (row["origin_utc"], row["timestamp_utc"], row["lead_hours"], row["actual_energy_wh"])


def paired_windows(candidate, reference, horizon):
    """Compare absolute errors for identical target windows, not unrelated samples."""
    if (not candidate or len(candidate) != len(reference) or len(candidate) % horizon
            or any(match_key(a) != match_key(b) for a, b in zip(candidate, reference))):
        raise ValueError("Unmatched forecast evidence")
    if len({row["timestamp_utc"] for row in candidate}) != len(candidate):
        raise ValueError("Duplicate target evidence")
    deltas = []
    for i in range(0, len(candidate), horizon):
        aa, bb = candidate[i:i+horizon], reference[i:i+horizon]
        if (len({r["origin_utc"] for r in aa}) != 1
                or [r["lead_hours"] for r in aa] != list(range(1, horizon+1))):
            raise ValueError("Invalid forecast window")
        absolute = lambda rows: sum(abs(r["predicted_energy_wh"] - r["actual_energy_wh"]) for r in rows)
        deltas.append(absolute(bb) - absolute(aa))
    return {"windows": len(deltas), "wins": sum(x > 0 for x in deltas),
            "ties": sum(x == 0 for x in deltas), "losses": sum(x < 0 for x in deltas),
            "mean_mae_gain_wh": round(sum(deltas)/len(candidate), 6)}


def study(seeds=DEFAULT_SEEDS, horizons=DEFAULT_HORIZONS, days=90, initial_hours=1440):
    seeds, horizons = tuple(seeds), tuple(horizons)
    if not 1 <= len(seeds) <= 5 or len(set(seeds)) != len(seeds):
        raise ValueError("Choose one to five distinct seeds")
    for seed in seeds:
        validate_parameters(seed, days)
    if (not 1 <= len(horizons) <= 4 or len(set(horizons)) != len(horizons)
            or any(type(h) is not int or not 1 <= h <= MAX_HORIZON for h in horizons)):
        raise ValueError("Choose one to four distinct supported horizons")
    if (type(initial_hours) is not int or initial_hours < max(MIN_HISTORY.values())
            or any(days*24 - initial_hours < h or (days*24 - initial_hours) % h for h in horizons)):
        raise ValueError("All horizons must cover the same complete held-out span")
    results = {}
    datasets = {}
    for seed in seeds:
        manifest, _ = dataset_bytes(seed, days)
        datasets[str(seed)] = manifest["files"]["observations.csv"]["sha256"]
    for horizon in horizons:
        pooled = {m: [] for m in ALL_METHODS}
        cases = {}
        window_counts = {m: {"wins": 0, "ties": 0, "losses": 0, "windows": 0} for m in ALL_METHODS}
        for seed in seeds:
            result = backtest(tuple(observations(seed, days)), initial_hours, horizon, methods=ALL_METHODS)
            ref = result["methods"][BASELINE]["predictions"]
            case = {}
            for method in ALL_METHODS:
                metric = result["methods"][method]
                rows = metric["predictions"]
                comparison = paired_windows(rows, ref, horizon)
                pooled[method].extend(rows)
                for field in window_counts[method]:
                    window_counts[method][field] += comparison[field]
                case[method] = {"metrics": metric["overall"], "paired": comparison}
            cases[str(seed)] = case
        summary = {m: score_rows(rows) for m, rows in pooled.items()}
        base_mae = summary[BASELINE]["mae_wh"]
        methods = {}
        for method, metric in summary.items():
            per_seed = [cases[str(s)][method]["metrics"]["mae_wh"] for s in seeds]
            methods[method] = {
                "pooled_metrics": metric, "seed_mae_range_wh": [min(per_seed), max(per_seed)],
                "mae_gain_vs_seasonal168_wh": round(base_mae-metric["mae_wh"], 6),
                "paired_windows": window_counts[method],
            }
        results[str(horizon)] = {"cases": cases, "methods": methods,
                                "rank_by_mae": sorted(methods, key=lambda m: (summary[m]["mae_wh"], m))}
    return {"schema_version": 1, "synthetic_only": True, "energy_unit": "Wh per hour",
            "seeds": list(seeds), "horizons": list(horizons), "days": days,
            "initial_history_hours": initial_hours, "dataset_sha256_by_seed": datasets,
            "paired_reference": BASELINE, "results": results}


def markdown(report):
    text = ["# Matched multi-seed research study", "",
            f"Seeds: {', '.join(map(str, report['seeds']))}; {report['days']} days per seed; "
            f"{report['initial_history_hours']} initial observed hours.", "",
            "Pooled error is calculated across all matched test observations, separately per horizon. "
            "The seed MAE range describes variation, not a confidence interval. Wins/ties/losses compare "
            "each disjoint origin with seasonal168 on identical targets.", ""]
    for h in report["horizons"]:
        case = report["results"][str(h)]
        text += [f"## {h}-hour forecasts", "", "| Method | Pooled MAE (Wh) | RMSE (Wh) | Seed MAE range (Wh) | Paired wins/ties/losses |",
                 "|---|---:|---:|---:|---:|"]
        for m in case["rank_by_mae"]:
            row = case["methods"][m]
            score, pair = row["pooled_metrics"], row["paired_windows"]
            low, high = row["seed_mae_range_wh"]
            text.append(f"| {m} | {score['mae_wh']:.3f} | {score['rmse_wh']:.3f} | {low:.3f}–{high:.3f} | "
                        f"{pair['wins']}/{pair['ties']}/{pair['losses']} |")
        text.append("")
    text += ["These are descriptive results on fictional data produced by the same generator. "
             "The seeds do not represent independent real sites, and temporal dependence prevents "
             "interpreting window wins as independent trials. No real-world performance guarantee.", ""]
    return "\n".join(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, nargs="+", default=DEFAULT_SEEDS)
    parser.add_argument("--horizons", type=int, nargs="+", default=DEFAULT_HORIZONS)
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--initial-hours", type=int, default=1440)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    result = study(args.seeds, args.horizons, args.days, args.initial_hours)
    if args.output.resolve() == args.report.resolve():
        parser.error("Output and report must be different files")
    for path, data in ((args.output, canonical(result)), (args.report, markdown(result).encode())):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print("Wrote", args.output, "and", args.report)


if __name__ == "__main__":
    main()
