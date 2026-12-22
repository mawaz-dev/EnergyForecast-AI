"""Generate and verify an independently reproducible synthetic hourly dataset."""
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import random

START = datetime(2025, 1, 6, tzinfo=timezone.utc)  # Monday, fixed experiment epoch.
FIELDS = ("timestamp_utc", "temperature_tenths_c", "energy_wh")
MIN_DAYS, MAX_DAYS = 14, 365
# Fixed hourly usage and temperature offsets; no external observations.
DAILY_LOAD = (820, 770, 750, 730, 760, 920, 1250, 1600, 1720, 1510, 1430, 1460,
              1540, 1510, 1440, 1470, 1680, 1980, 2270, 2330, 2160, 1720, 1320, 990)
DAILY_TEMP = (-35, -40, -44, -46, -45, -39, -32, -20, 0, 18, 35, 50,
              62, 68, 65, 57, 46, 32, 17, 2, -10, -18, -25, -30)


@dataclass(frozen=True)
class Observation:
    timestamp: datetime
    temperature_tenths_c: int
    energy_wh: int


def validate_parameters(seed, days):
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Seed must be an unsigned 32-bit integer")
    if type(days) is not int or not MIN_DAYS <= days <= MAX_DAYS:
        raise ValueError(f"Days must be in [{MIN_DAYS},{MAX_DAYS}]")


def timestamp(value):
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def observations(seed=2026, days=90):
    validate_parameters(seed, days)
    rng = random.Random(seed)
    for index in range(days * 24):
        at = START + timedelta(hours=index)
        day, hour = divmod(index, 24)
        # Bounded triangular seasonal drift, daily profile, weekend and noise.
        phase = day % 180
        season = (90 - abs(phase - 90)) - 45
        temp = 185 + season + DAILY_TEMP[hour] + rng.randint(-12, 12)
        weekend = at.weekday() >= 5
        occupancy = -180 if weekend and 7 <= hour <= 16 else 90 if weekend else 0
        thermal_load = max(0, 160-temp)*3 + max(0, temp-240)*4
        energy = max(1, DAILY_LOAD[hour] + occupancy + thermal_load + day + rng.randint(-95, 95))
        yield Observation(at, temp, energy)


def canonical(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def dataset_bytes(seed=2026, days=90):
    stream = StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(FIELDS)
    for row in observations(seed, days):
        writer.writerow((timestamp(row.timestamp), row.temperature_tenths_c, row.energy_wh))
    csv_bytes = stream.getvalue().encode("utf-8")
    manifest = {
        "schema_version": 1, "synthetic_only": True, "seed": seed, "days": days,
        "rows": days*24, "start_utc": timestamp(START),
        "end_utc": timestamp(START+timedelta(hours=days*24-1)),
        "interval_minutes": 60, "energy_unit": "Wh per hour",
        "temperature_unit": "tenths of degrees Celsius",
        "files": {"observations.csv": {"bytes": len(csv_bytes), "sha256": sha256(csv_bytes).hexdigest()}},
    }
    return manifest, csv_bytes


def export_dataset(directory, seed=2026, days=90):
    manifest, csv_bytes = dataset_bytes(seed, days)
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=False)
    (root / "observations.csv").write_bytes(csv_bytes)
    (root / "manifest.json").write_bytes(canonical(manifest))
    return manifest


def read_verified(directory):
    """Accept only exact canonical output of the specified synthetic generator."""
    root = Path(directory)
    if root.is_symlink() or set(p.name for p in root.iterdir()) != {"manifest.json", "observations.csv"}:
        raise ValueError("Expected an exact synthetic dataset directory")
    manifest_path, data_path = root / "manifest.json", root / "observations.csv"
    if (any(p.is_symlink() or not p.is_file() for p in (manifest_path, data_path))
            or manifest_path.stat().st_size > 4096 or data_path.stat().st_size > 1024*1024):
        raise ValueError("Unexpected dataset file type or size")
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    if not isinstance(manifest, dict):
        raise ValueError("Invalid dataset manifest")
    replay_manifest, replay_csv = dataset_bytes(manifest.get("seed"), manifest.get("days"))
    if raw != canonical(replay_manifest) or data_path.read_bytes() != replay_csv:
        raise ValueError("Dataset differs from canonical seed replay")
    return replay_manifest, list(observations(replay_manifest["seed"], replay_manifest["days"]))
