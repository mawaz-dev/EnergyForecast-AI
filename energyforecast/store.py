"""Content-addressed experiment storage; only generated reports are recorded."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from energyforecast.dataset import canonical
from energyforecast.evaluation import backtest
from energyforecast.external import read_dataset
from energyforecast.forecast import ALL_METHODS
from energyforecast.intervals import interval_study

VERSION = 1
SCHEMA = """
CREATE TABLE IF NOT EXISTS experiments (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK(kind IN ('backtest', 'interval')),
    dataset_sha256 TEXT NOT NULL,
    provenance TEXT NOT NULL,
    report TEXT NOT NULL
);
"""


def connect(path, readonly=False):
    path = Path(path)
    if readonly:
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        db.execute("PRAGMA query_only=ON")
    else:
        db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    try:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if not readonly and version == 0:
            if db.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]:
                raise ValueError("Refusing to initialize an existing unrelated database")
            with db:
                db.executescript(SCHEMA)
                db.execute(f"PRAGMA user_version={VERSION}")
        elif version != VERSION:
            raise ValueError("Unsupported experiment database version")
        return db
    except Exception:
        db.close()
        raise


def record(path, directory, kind="backtest", *, initial_hours=1440, horizon=24,
           train_hours=720, calibration_hours=720, coverage=90, methods=ALL_METHODS):
    manifest, rows = read_dataset(directory)
    if kind == "backtest":
        report = backtest(rows, initial_hours, horizon, methods=methods)
    elif kind == "interval":
        report = interval_study(rows, train_hours, calibration_hours, horizon, coverage)
    else:
        raise ValueError("Unknown experiment kind")
    report.update(dataset_sha256=manifest["files"]["observations.csv"]["sha256"],
                  synthetic_only=manifest["synthetic_only"],
                  provenance=manifest.get("provenance", "synthetic_seed_replay"))
    identifier = sha256(canonical({"kind": kind, "report": report})).hexdigest()
    encoded = canonical(report).decode("utf-8")
    with closing(connect(path)) as db, db:
        db.execute("INSERT OR IGNORE INTO experiments VALUES (?, ?, ?, ?, ?)",
                   (identifier, kind, report["dataset_sha256"], report["provenance"], encoded))
        if db.execute("SELECT kind, report FROM experiments WHERE id=?", (identifier,)).fetchone()[:] != (kind, encoded):
            raise ValueError("Stored experiment differs from its content address")
    return identifier


def list_runs(path, limit=50, offset=0):
    if type(limit) is not int or not 1 <= limit <= 100 or type(offset) is not int or not 0 <= offset <= 100000:
        raise ValueError("Invalid pagination")
    with closing(connect(path, readonly=True)) as db:
        return [dict(row) for row in db.execute(
            "SELECT id, kind, dataset_sha256, provenance FROM experiments ORDER BY id LIMIT ? OFFSET ?",
            (limit, offset))]


def get_run(path, identifier):
    if not isinstance(identifier, str) or len(identifier) != 64 or any(c not in "0123456789abcdef" for c in identifier):
        raise ValueError("Invalid experiment identifier")
    with closing(connect(path, readonly=True)) as db:
        row = db.execute("SELECT * FROM experiments WHERE id=?", (identifier,)).fetchone()
    if row is None:
        return None
    report = json.loads(row["report"])
    if (sha256(canonical({"kind": row["kind"], "report": report})).hexdigest() != identifier
            or report["dataset_sha256"] != row["dataset_sha256"] or report["provenance"] != row["provenance"]):
        raise ValueError("Experiment integrity check failed")
    return {"id": row["id"], "kind": row["kind"], "report": report}
