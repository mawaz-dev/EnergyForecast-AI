"""Chronologically separated residual calibration and interval evaluation."""
from collections import defaultdict

from energyforecast.dataset import timestamp
from energyforecast.evaluation import metrics
from energyforecast.forecast import MAX_HORIZON, validate_history
from energyforecast.learned import MIN_TRAINING_HOURS, fit, predict
from energyforecast.model_io import envelope


def residual_radius(errors, coverage_percent):
    """Finite-sample absolute-residual rank, without distributional guarantees."""
    if type(coverage_percent) is not int or not 50 <= coverage_percent <= 95:
        raise ValueError("Coverage target must be an integer from 50 to 95 percent")
    if not errors or any(type(value) is not int or value < 0 for value in errors):
        raise ValueError("Expected non-negative integer absolute residuals")
    # Exact integer ceiling of (n+1)*(coverage/100).
    rank = ((len(errors)+1)*coverage_percent+99)//100
    if rank > len(errors):
        raise ValueError("Insufficient calibration windows for requested residual rank")
    return sorted(errors)[rank-1]


def interval_bounds(predicted, radius):
    if any(type(v) is not int or v < 0 for v in (predicted, radius)):
        raise ValueError("Expected nonnegative integer Wh prediction and radius")
    return max(0, predicted-radius), predicted+radius


def _records(model, rows, start, stop, horizon):
    """Keep every prediction frozen before accessing its held-out target."""
    for cutoff in range(start, stop-horizon+1, horizon):
        result = predict(model, rows[:cutoff], horizon)
        origin = result["last_observed_utc"]
        actual = rows[cutoff:cutoff+horizon]
        for predicted, observed in zip(result["predictions"], actual):
            if predicted["timestamp_utc"] != timestamp(observed.timestamp):
                raise ValueError("Interval forecast and observation are misaligned")
            actual_wh = observed.energy_wh
            yield {"origin_utc": origin, **predicted, "actual_energy_wh": actual_wh,
                   "signed_error_wh": predicted["predicted_energy_wh"]-actual_wh,
                   "absolute_error_wh": abs(predicted["predicted_energy_wh"]-actual_wh)}


def interval_metrics(rows, coverage_percent):
    if not rows:
        raise ValueError("Cannot score an empty interval sequence")
    if type(coverage_percent) is not int or not 50 <= coverage_percent <= 95:
        raise ValueError("Invalid coverage target")
    width, covered, below, above, score = 0, 0, 0, 0, 0.0
    penalty = 200/(100-coverage_percent)  # Winkler interval score.
    for row in rows:
        actual, low, high = (row[k] for k in ("actual_energy_wh", "lower_wh", "upper_wh"))
        if any(type(v) is not int or v < 0 for v in (actual, low, high)) or low > high:
            raise ValueError("Invalid interval observation")
        width += high-low
        covered += int(low <= actual <= high)
        below += int(actual < low)
        above += int(actual > high)
        score += (high-low) + penalty * (max(0, low-actual)+max(0, actual-high))
    n = len(rows)
    return {"observations": n, "covered": covered, "below_interval": below, "above_interval": above,
            "coverage_percent": round(100*covered/n, 6), "mean_width_wh": round(width/n, 6),
            "mean_interval_score_wh": round(score/n, 6)}


def interval_study(rows, train_hours=720, calibration_hours=720, horizon=24, coverage_percent=90):
    """Fit once; calibrate lead-wise residual radii; evaluate only later windows."""
    rows = tuple(rows)
    validate_history(rows)
    if type(horizon) is not int or not 1 <= horizon <= MAX_HORIZON:
        raise ValueError("Interval horizon must be 1–168 hours")
    if type(train_hours) is not int or train_hours < MIN_TRAINING_HOURS:
        raise ValueError("Training requires at least 336 hours")
    if type(calibration_hours) is not int or calibration_hours <= 0 or calibration_hours % horizon:
        raise ValueError("Calibration hours must consist of complete forecast windows")
    calibration_end = train_hours + calibration_hours
    if calibration_end + horizon > len(rows):
        raise ValueError("Training and calibration must leave at least one complete test window")
    # Validate requested rank before computing any predictions.
    residual_radius([0]*(calibration_hours//horizon), coverage_percent)
    model = fit(rows[:train_hours])
    digest = envelope(model)["sha256"]
    calibration = list(_records(model, rows, train_hours, calibration_end, horizon))
    residuals = defaultdict(list)
    for row in calibration:
        residuals[row["lead_hours"]].append(row["absolute_error_wh"])
    radii = {lead: residual_radius(residuals[lead], coverage_percent) for lead in range(1, horizon+1)}
    # Radii are frozen before test forecasting starts. Model is never refit.
    test_records = []
    for row in _records(model, rows, calibration_end, len(rows), horizon):
        lower, upper = interval_bounds(row["predicted_energy_wh"], radii[row["lead_hours"]])
        test_records.append({**row, "lower_wh": lower, "upper_wh": upper,
                             "covered": lower <= row["actual_energy_wh"] <= upper})
    overall = interval_metrics(test_records, coverage_percent)
    overall["point_metrics"] = metrics([r["actual_energy_wh"] for r in test_records],
                                       [r["predicted_energy_wh"] for r in test_records])
    by_lead = {}
    for lead in range(1, horizon+1):
        block = [row for row in test_records if row["lead_hours"] == lead]
        by_lead[str(lead)] = {"calibration_residual_count": len(residuals[lead]),
                              "radius_wh": radii[lead], **interval_metrics(block, coverage_percent)}
    return {
        "schema_version": 1, "method": "ridge_weekly", "interval_method": "leadwise_absolute_residual_rank",
        "energy_unit": "Wh per hour", "nominal_coverage_percent": coverage_percent,
        "horizon_hours": horizon, "training_hours": train_hours, "calibration_hours": calibration_hours,
        "training_sha256": model.training_sha256, "model_sha256": digest,
        "training_end_utc": timestamp(rows[train_hours-1].timestamp),
        "calibration_start_utc": timestamp(rows[train_hours].timestamp),
        "calibration_end_utc": timestamp(rows[calibration_end-1].timestamp),
        "test_start_utc": timestamp(rows[calibration_end].timestamp),
        "test_end_utc": test_records[-1]["timestamp_utc"],
        "unscored_tail_hours": len(rows)-calibration_end-len(test_records),
        "overall": overall, "by_lead_hours": by_lead,
        "calibration_records": calibration, "test_records": test_records,
    }


def markdown(report):
    overall = report["overall"]
    lines = [
        "# Generated residual interval study", "",
        f"Fit: {report['training_hours']} hours; calibration: {report['calibration_hours']} hours; "
        f"test: {overall['observations']} hours; horizon: {report['horizon_hours']} hours.",
        f"Target coverage: {report['nominal_coverage_percent']}%.",
        "", "| Test metric | Observed value |", "|---|---:|",
        f"| Coverage | {overall['coverage_percent']:.3f}% |",
        f"| Covered hours | {overall['covered']} / {overall['observations']} |",
        f"| Below interval | {overall['below_interval']} |",
        f"| Above interval | {overall['above_interval']} |",
        f"| Mean interval width | {overall['mean_width_wh']:.3f} Wh |",
        f"| Mean interval score | {overall['mean_interval_score_wh']:.3f} Wh |",
        f"| Point MAE | {overall['point_metrics']['mae_wh']:.3f} Wh |",
        "", "Model and interval radii are frozen before the test period. Observed coverage is descriptive; "
        "time dependence and changing demand invalidate automatic coverage guarantees.", "",
        "| Lead (hours) | Calibration radius (Wh) | Test coverage (%) |", "|---:|---:|---:|",
    ]
    for lead, row in sorted(report["by_lead_hours"].items(), key=lambda item: int(item[0])):
        lines.append(f"| {lead} | {row['radius_wh']} | {row['coverage_percent']:.3f} |")
    return "\n".join(lines) + "\n"
