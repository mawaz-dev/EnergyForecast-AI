"""History-only multi-step forecasts with interpretable baseline methods."""
from collections import defaultdict
from datetime import timedelta, timezone

from energyforecast.dataset import Observation, timestamp

METHODS = ("persistence", "seasonal24", "seasonal168", "hour_of_week_mean")
ALL_METHODS = (*METHODS, "ridge_weekly")
MIN_HISTORY = {"persistence": 1, "seasonal24": 24, "seasonal168": 168, "hour_of_week_mean": 168, "ridge_weekly": 336}
MAX_HORIZON = 168


def validate_history(history):
    if not history:
        raise ValueError("Forecast requires non-empty history")
    for row in history:
        if (not isinstance(row, Observation) or row.timestamp.tzinfo != timezone.utc
                or row.timestamp.minute or row.timestamp.second or row.timestamp.microsecond
                or type(row.energy_wh) is not int or row.energy_wh < 0):
            raise ValueError("History requires hourly UTC timestamps and non-negative integer Wh")
    if any(b.timestamp-a.timestamp != timedelta(hours=1) for a, b in zip(history, history[1:])):
        raise ValueError("History must be contiguous and chronological")


def forecast(history, horizon=24, method="seasonal168"):
    """Predict hours after the last observed hour; never access future rows.

    Seasonal predictions repeat the last observed full period when a target
    lies more than one period beyond the origin. The weekly mean pools only
    the observed rows for the relevant UTC weekday/hour.
    """
    history = tuple(history)
    if method not in ALL_METHODS:
        raise ValueError("Unknown forecasting method")
    if type(horizon) is not int or not 1 <= horizon <= MAX_HORIZON:
        raise ValueError(f"Horizon must be in [1,{MAX_HORIZON}] hours")
    validate_history(history)
    if len(history) < MIN_HISTORY[method]:
        raise ValueError(f"{method} requires at least {MIN_HISTORY[method]} observed hours")
    if method == "ridge_weekly":
        from energyforecast.learned import fit_forecast
        return fit_forecast(history, horizon)
    last = history[-1].timestamp
    values = [row.energy_wh for row in history]
    groups = defaultdict(list)
    if method == "hour_of_week_mean":
        for row in history:
            groups[(row.timestamp.weekday(), row.timestamp.hour)].append(row.energy_wh)
    predictions = []
    for lead in range(1, horizon + 1):
        target = last + timedelta(hours=lead)
        if method == "persistence":
            predicted = values[-1]
        elif method in ("seasonal24", "seasonal168"):
            period = 24 if method == "seasonal24" else 168
            predicted = values[-period + ((lead - 1) % period)]
        else:
            group = groups[(target.weekday(), target.hour)]
            # Integer nearest Wh, with ties rounded upward.
            predicted = (2*sum(group)+len(group))//(2*len(group))
        predictions.append({"timestamp_utc": timestamp(target), "lead_hours": lead,
                            "predicted_energy_wh": predicted})
    return {"schema_version": 1, "method": method, "history_hours": len(history),
            "last_observed_utc": timestamp(last), "horizon_hours": horizon,
            "energy_unit": "Wh per hour", "predictions": predictions}


def forecast_prefix(rows, history_hours, horizon=24, method="seasonal168"):
    """Freeze the observation cutoff before forecasting or evaluating."""
    if type(history_hours) is not int or not 1 <= history_hours <= len(rows):
        raise ValueError("History hours must select a non-empty observed prefix")
    return forecast(rows[:history_hours], horizon, method)
