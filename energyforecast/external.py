"""Bounded external hourly CSV ingestion. Input provenance is self-reported."""
import csv
from datetime import datetime, timezone
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re

from energyforecast.dataset import FIELDS, Observation, canonical, read_verified, timestamp
from energyforecast.forecast import validate_history

MAX_BYTES = 1024 * 1024
MAX_ROWS = 8760


def parse_csv(raw):
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("CSV size outside allowed range")
    reader = csv.reader(StringIO(raw.decode("utf-8"), newline=""), strict=True)
    rows = []
    try:
        if next(reader, None) != list(FIELDS):
            raise ValueError("CSV must use the exact timestamp, temperature and energy headers")
        for line in reader:
            if len(line) != 3 or len(rows) >= MAX_ROWS:
                raise ValueError("Invalid CSV columns or too many rows")
            at, temp, energy = line
            dt = datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            if timestamp(dt) != at or not re.fullmatch(r"-?[0-9]{1,4}", temp) or not re.fullmatch(r"[0-9]{1,10}", energy):
                raise ValueError("Expected canonical UTC timestamp and bounded integer readings")
            t, e = int(temp), int(energy)
            if not -900 <= t <= 700 or not 0 <= e <= 10**9:
                raise ValueError("Reading outside supported bounds")
            rows.append(Observation(dt, t, e))
    except csv.Error as exc:
        raise ValueError("Malformed CSV") from exc
    validate_history(rows)
    return rows


def manifest_for(raw, rows, source):
    if not isinstance(source, str) or not 1 <= len(source) <= 200 or not source.strip() or not source.isprintable():
        raise ValueError("Provide a short printable source description")
    return {"schema_version": 1, "synthetic_only": False, "provenance": "external_unverified",
            "source": source, "rows": len(rows), "start_utc": timestamp(rows[0].timestamp),
            "end_utc": timestamp(rows[-1].timestamp), "interval_minutes": 60,
            "energy_unit": "Wh per hour", "temperature_unit": "tenths of degrees Celsius",
            "files": {"observations.csv": {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}}}


def _bounded_file(path, limit):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= limit:
        raise ValueError("Expected a bounded regular input file")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Input exceeds size limit")
    return raw


def import_csv(path, directory, source):
    raw = _bounded_file(path, MAX_BYTES)
    rows = parse_csv(raw)
    manifest = manifest_for(raw, rows, source)
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=False)
    (root / "observations.csv").write_bytes(raw)
    (root / "manifest.json").write_bytes(canonical(manifest))
    return manifest


def read_dataset(directory):
    root = Path(directory)
    if root.is_symlink() or set(p.name for p in root.iterdir()) != {"manifest.json", "observations.csv"}:
        raise ValueError("Expected an exact dataset directory")
    raw_manifest = _bounded_file(root / "manifest.json", 4096)
    manifest = json.loads(raw_manifest)
    if not isinstance(manifest, dict):
        raise ValueError("Invalid dataset manifest")
    if manifest.get("synthetic_only") is True:
        return read_verified(root)
    raw = _bounded_file(root / "observations.csv", MAX_BYTES)
    rows = parse_csv(raw)
    expected = manifest_for(raw, rows, manifest.get("source"))
    if raw_manifest != canonical(expected):
        raise ValueError("External dataset manifest or file digest mismatch")
    return expected, rows
