"""Versioned, non-executable, content-addressed ridge model serialization."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from math import isfinite
from pathlib import Path
import json
import re

from energyforecast.dataset import canonical, timestamp
from energyforecast.learned import FEATURES, METHOD, MIN_TRAINING_HOURS, MAX_TRAINING_HOURS, RidgeModel

MAX_MODEL_BYTES = 32 * 1024
MAX_COEFFICIENT = 10**9


def _date(text):
    if not isinstance(text, str):
        raise ValueError("Invalid UTC timestamp")
    try:
        value = datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise ValueError("Invalid UTC timestamp") from exc
    if timestamp(value) != text or value.minute or value.second:
        raise ValueError("Expected canonical hourly UTC timestamp")
    return value


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def envelope(model):
    if not isinstance(model, RidgeModel):
        raise ValueError("Expected a ridge model")
    payload = {
        "schema_version": 1, "algorithm": METHOD, "target_unit": "kWh",
        "output_unit": "Wh per hour", "features": list(FEATURES),
        "alpha": model.alpha, "coefficients": list(model.coefficients),
        "training": {"hours": model.training_hours, "start_utc": model.start_utc,
                     "last_observed_utc": model.last_observed_utc, "sha256": model.training_sha256},
    }
    result = {"model": payload, "sha256": sha256(canonical(payload)).hexdigest()}
    decode(result)
    return result


def decode(value):
    if not isinstance(value, dict) or set(value) != {"model", "sha256"}:
        raise ValueError("Invalid model envelope")
    model = value["model"]
    if (not isinstance(model, dict) or set(model) != {"schema_version", "algorithm", "target_unit",
                                                      "output_unit", "features", "alpha",
                                                      "coefficients", "training"}):
        raise ValueError("Invalid model fields")
    if (type(model["schema_version"]) is not int or model["schema_version"] != 1
            or model["algorithm"] != METHOD or model["target_unit"] != "kWh"
            or model["output_unit"] != "Wh per hour" or model["features"] != list(FEATURES)):
        raise ValueError("Unsupported model feature or unit contract")
    alpha, coefficients = model["alpha"], model["coefficients"]
    if (not _number(alpha) or not 0.001 <= alpha <= 1000
            or not isinstance(coefficients, list) or len(coefficients) != len(FEATURES)
            or any(not _number(x) or abs(x) > MAX_COEFFICIENT for x in coefficients)):
        raise ValueError("Invalid ridge parameters")
    train = model["training"]
    if (not isinstance(train, dict) or set(train) != {"hours", "start_utc", "last_observed_utc", "sha256"}
            or type(train["hours"]) is not int
            or not MIN_TRAINING_HOURS <= train["hours"] <= MAX_TRAINING_HOURS
            or not isinstance(train["sha256"], str) or not re.fullmatch("[0-9a-f]{64}", train["sha256"])):
        raise ValueError("Invalid training provenance")
    if _date(train["last_observed_utc"]) - _date(train["start_utc"]) != timedelta(hours=train["hours"]-1):
        raise ValueError("Training timestamp span differs from stated hours")
    if not isinstance(value["sha256"], str) or value["sha256"] != sha256(canonical(model)).hexdigest():
        raise ValueError("Model digest mismatch")
    return RidgeModel(train["hours"], train["start_utc"], train["last_observed_utc"],
                      train["sha256"], float(alpha), tuple(float(x) for x in coefficients))


def write_model(path, model):
    value = envelope(model)
    with Path(path).open("xb") as stream:
        stream.write(canonical(value))
    return value


def read_model(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= MAX_MODEL_BYTES:
        raise ValueError("Expected a bounded regular JSON model file")
    raw = path.read_bytes()
    try:
        value = json.loads(raw.decode("utf-8"))
        model = decode(value)
        if canonical(value) != raw:
            raise ValueError("Model must use canonical JSON encoding")
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        raise ValueError("Invalid serialized model: " + str(exc)) from exc
    return model, value["sha256"]
