"""Leakage-aware rolling-origin evaluation with disjoint target windows."""
from collections import defaultdict
from math import sqrt

from energyforecast.dataset import timestamp
from energyforecast.forecast import ALL_METHODS, METHODS, MAX_HORIZON, MIN_HISTORY, forecast_prefix, validate_history


def metrics(actual, predicted):
    """Aggregate absolute, squared, signed and percentage forecast errors."""
    if len(actual) != len(predicted) or not actual:
        raise ValueError("Metrics need equally sized, non-empty sequences")
    if any(type(v) is not int or v < 0 for v in (*actual, *predicted)):
        raise ValueError("Metrics require non-negative integer Wh observations")
    n = len(actual)
    errors = [p-a for a, p in zip(actual, predicted)]
    absolute = sum(abs(e) for e in errors)
    squared = sum(e*e for e in errors)
    nonzero = [abs(e)/a for e, a in zip(errors, actual) if a]
    return {
        "observations": n, "absolute_error_wh": absolute,
        "squared_error_wh2": squared, "signed_error_wh": sum(errors),
        "actual_total_wh": sum(actual),
        "mae_wh": round(absolute/n, 6), "rmse_wh": round(sqrt(squared/n), 6),
        "bias_wh": round(sum(errors)/n, 6),
        "wape_percent": round(100*absolute/sum(actual), 6) if sum(actual) else None,
        "mape_percent": round(100*sum(nonzero)/len(nonzero), 6) if nonzero else None,
        "mape_observations": len(nonzero),
    }


def score_rows(rows):
    return metrics([row["actual_energy_wh"] for row in rows],
                   [row["predicted_energy_wh"] for row in rows])


def backtest(rows, initial_hours=None, horizon=24, stride=None, methods=METHODS):
    """Use expanding past-only history; score each target hour at most once per method."""
    rows = tuple(rows)
    validate_history(rows)
    methods = tuple(methods)
    if not methods or len(set(methods)) != len(methods) or any(m not in ALL_METHODS for m in methods):
        raise ValueError("Select distinct supported forecasting methods")
    if type(horizon) is not int or not 1 <= horizon <= MAX_HORIZON:
        raise ValueError("Invalid evaluation horizon")
    stride = horizon if stride is None else stride
    if type(stride) is not int or not horizon <= stride <= 24*365:
        raise ValueError("Stride must be at least horizon, preventing overlapping target windows")
    minimum = max(MIN_HISTORY[m] for m in methods)
    if initial_hours is None:
        initial_hours = max(minimum, (len(rows)*2//3)//24*24)
    if type(initial_hours) is not int or not minimum <= initial_hours <= len(rows)-horizon:
        raise ValueError("Initial history must allow at least one full held-out target window")
    origins = range(initial_hours, len(rows)-horizon+1, stride)
    evidence = defaultdict(list)
    windows = []
    for cutoff in origins:
        window = {"history_hours": cutoff, "last_observed_utc": timestamp(rows[cutoff-1].timestamp),
                  "first_target_utc": timestamp(rows[cutoff].timestamp),
                  "last_target_utc": timestamp(rows[cutoff+horizon-1].timestamp)}
        windows.append(window)
        # Freeze the predictor's access to observed rows before looking at actuals.
        predictions = {m: forecast_prefix(rows, cutoff, horizon, m)["predictions"] for m in methods}
        actual = rows[cutoff:cutoff+horizon]
        for method, forecasts in predictions.items():
            for expected, predicted in zip(actual, forecasts):
                if predicted["timestamp_utc"] != timestamp(expected.timestamp):
                    raise ValueError("Forecast timestamps do not align with held-out observations")
                evidence[method].append({
                    "origin_utc": window["last_observed_utc"], **predicted,
                    "actual_energy_wh": expected.energy_wh,
                })
    results = {}
    for method in methods:
        items = evidence[method]
        by_lead = {str(lead): score_rows([r for r in items if r["lead_hours"] == lead])
                   for lead in range(1, horizon+1)}
        results[method] = {"overall": score_rows(items), "by_lead_hours": by_lead,
                           "predictions": items}
    ranking = sorted(methods, key=lambda m: (results[m]["overall"]["mae_wh"], m))
    return {"schema_version": 1, "strategy": "expanding_window_disjoint_targets",
            "energy_unit": "Wh per hour", "initial_history_hours": initial_hours,
            "horizon_hours": horizon, "stride_hours": stride, "dataset_hours": len(rows),
            "windows": windows, "scored_hours_per_method": len(windows)*horizon,
            "rank_by_mae": ranking, "methods": results}


def markdown(report):
    lines = ["# Generated learned-model comparison" if "ridge_weekly" in report["methods"] else "# Generated baseline comparison", "",
             f"Initial observed history: {report['initial_history_hours']} hours.",
             f"Forecast horizon: {report['horizon_hours']} hours; "
             f"{len(report['windows'])} disjoint origins; "
             f"{report['scored_hours_per_method']} held-out hours per method.",
             "", "| Method | MAE (Wh) | RMSE (Wh) | Bias (Wh) | WAPE (%) |",
             "|---|---:|---:|---:|---:|"]
    for method in report["rank_by_mae"]:
        row = report["methods"][method]["overall"]
        lines.append("| " + " | ".join([method, *(f"{row[key]:.3f}" if row[key] is not None else "undefined"
                                                  for key in ("mae_wh", "rmse_wh", "bias_wh", "wape_percent"))]) + " |")
    lines += ["", ("Positive bias means overprediction. Results are descriptive for the verified synthetic dataset only."
               if report.get("synthetic_only", True) else
               "Positive bias means overprediction. Imported observations have unverified external provenance."), ""]
    return "\n".join(lines)
