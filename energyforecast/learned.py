"""Small deterministic ridge regression with calendar and observed weekly lag features."""
from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
from math import isfinite, sqrt

from energyforecast.dataset import canonical, timestamp
from energyforecast.forecast import MAX_HORIZON, validate_history

METHOD = "ridge_weekly"
LAG = 168
MIN_TRAINING_HOURS = 336
MAX_TRAINING_HOURS = 24 * 365
MAX_ENERGY_WH = 10**9
ALPHA = 0.1
FEATURES = ("intercept", "weeks_since_start", "weekly_lag_kwh", "weekend",
            *(f"hour_{h:02d}" for h in range(1, 24)),
            *(f"weekend_hour_{h:02d}" for h in range(1, 24)))


@dataclass(frozen=True)
class RidgeModel:
    training_hours: int
    start_utc: str
    last_observed_utc: str
    training_sha256: str
    alpha: float
    coefficients: tuple[float, ...]


def history_digest(history):
    # Temperature is not used; the training fingerprint covers timestamp and demand.
    return sha256(canonical([[timestamp(row.timestamp), row.energy_wh] for row in history])).hexdigest()


def _validate_training_history(history):
    validate_history(history)
    if not MIN_TRAINING_HOURS <= len(history) <= MAX_TRAINING_HOURS:
        raise ValueError("Ridge training requires 336–8760 observed hours")
    if any(row.energy_wh > MAX_ENERGY_WH for row in history):
        raise ValueError("Energy magnitude exceeds the model input bound")


def _sparse_features(index, target, lag_wh):
    weekend = target.weekday() >= 5
    features = [(0, 1.0), (1, index / LAG), (2, lag_wh / 1000)]
    if weekend:
        features.append((3, 1.0))
    if target.hour:
        features.append((3 + target.hour, 1.0))
        if weekend:
            features.append((26 + target.hour, 1.0))
    return features


def _solve_positive_definite(matrix, rhs):
    """Cholesky solve for the symmetric positive-definite ridge system."""
    n = len(rhs)
    lower = [[0.0]*n for _ in range(n)]
    for i in range(n):
        for j in range(i+1):
            value = matrix[i][j] - sum(lower[i][k]*lower[j][k] for k in range(j))
            if i == j:
                if not isfinite(value) or value <= 0:
                    raise ValueError("Unable to solve ridge system")
                lower[i][j] = sqrt(value)
            else:
                lower[i][j] = value / lower[j][j]
    y = [0.0]*n
    for i in range(n):
        y[i] = (rhs[i]-sum(lower[i][j]*y[j] for j in range(i))) / lower[i][i]
    result = [0.0]*n
    for i in range(n-1, -1, -1):
        result[i] = (y[i]-sum(lower[j][i]*result[j] for j in range(i+1, n))) / lower[i][i]
    if not all(isfinite(x) for x in result):
        raise ValueError("Non-finite model coefficient")
    return tuple(round(x, 12) for x in result)


def fit(history, alpha=ALPHA):
    """Train on past observations only; hourly lag comes from a full observed week."""
    history = tuple(history)
    _validate_training_history(history)
    if type(alpha) not in (int, float) or not isfinite(alpha) or not 0.001 <= alpha <= 1000:
        raise ValueError("Ridge alpha must be finite and in [0.001, 1000]")
    n = len(FEATURES)
    gram = [[0.0]*n for _ in range(n)]
    rhs = [0.0]*n
    for index in range(LAG, len(history)):
        row = history[index]
        features = _sparse_features(index, row.timestamp, history[index-LAG].energy_wh)
        target = row.energy_wh / 1000
        for i, value in features:
            rhs[i] += value * target
            for j, other in features:
                gram[i][j] += value * other
    # Intercept is deliberately not penalized.
    for i in range(1, n):
        gram[i][i] += alpha
    coefficients = _solve_positive_definite(gram, rhs)
    return RidgeModel(len(history), timestamp(history[0].timestamp),
                      timestamp(history[-1].timestamp), history_digest(history),
                      float(alpha), coefficients)


def predict(model, history, horizon=24):
    """Forecast from a verified observed history with no unavailable future features."""
    history = tuple(history)
    _validate_training_history(history)
    if type(horizon) is not int or not 1 <= horizon <= MAX_HORIZON:
        raise ValueError("Horizon must be in [1,168] hours")
    if not isinstance(model, RidgeModel) or not MIN_TRAINING_HOURS <= model.training_hours <= len(history):
        raise ValueError("Model requires its original observed training prefix")
    training = history[:model.training_hours]
    if (timestamp(training[0].timestamp) != model.start_utc
            or timestamp(training[-1].timestamp) != model.last_observed_utc
            or history_digest(training) != model.training_sha256):
        raise ValueError("Training history does not match model provenance")
    if len(model.coefficients) != len(FEATURES) or not all(isfinite(x) for x in model.coefficients):
        raise ValueError("Invalid ridge coefficients")
    last = history[-1].timestamp
    predictions = []
    for lead in range(1, horizon+1):
        index = len(history) + lead - 1
        target = last + timedelta(hours=lead)
        # lead <= 168, so even the final forecast uses a previously observed lag.
        lag_wh = history[index-LAG].energy_wh
        value = sum(model.coefficients[i]*v for i, v in _sparse_features(index, target, lag_wh))
        predicted = max(0, round(value*1000))
        predictions.append({"timestamp_utc": timestamp(target), "lead_hours": lead,
                            "predicted_energy_wh": predicted})
    return {"schema_version": 1, "method": METHOD, "history_hours": len(history),
            "last_observed_utc": timestamp(last), "horizon_hours": horizon,
            "energy_unit": "Wh per hour", "training_hours": model.training_hours,
            "training_sha256": model.training_sha256, "alpha": model.alpha,
            "predictions": predictions}


def fit_forecast(history, horizon=24):
    history = tuple(history)
    return predict(fit(history), history, horizon)
