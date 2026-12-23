from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from energyforecast.dataset import export_dataset
from energyforecast.store import get_run, list_runs, record


class StoreTests(unittest.TestCase):
    def test_idempotence_and_readback(self):
        with TemporaryDirectory() as tmp:
            data, db = Path(tmp)/"data", Path(tmp)/"runs.db"
            export_dataset(data, 7, 15)
            opts = dict(initial_hours=336, methods=("persistence",), horizon=12)
            first = record(db, data, **opts)
            self.assertEqual(first, record(db, data, **opts))
            second = record(db, data, **{**opts, "horizon": 24})
            self.assertNotEqual(first, second)
            self.assertEqual(len(list_runs(db)), 2)
            self.assertEqual(len(list_runs(db, 1, 1)), 1)
            result = get_run(db, first)
            self.assertEqual(result["report"]["horizon_hours"], 12)
            self.assertEqual(result["report"]["provenance"], "synthetic_seed_replay")
            self.assertIsNone(get_run(db, "0"*64))
            with sqlite3.connect(db) as conn:
                conn.execute("UPDATE experiments SET report='{}' WHERE id=?", (first,))
            with self.assertRaises(ValueError):
                get_run(db, first)

    def test_read_does_not_create_database(self):
        with TemporaryDirectory() as tmp:
            db = Path(tmp)/"missing.db"
            with self.assertRaises(sqlite3.OperationalError):
                list_runs(db)
            self.assertFalse(db.exists())

    def test_invalid_pagination(self):
        with self.assertRaises(ValueError):
            list_runs("unused", 101)
