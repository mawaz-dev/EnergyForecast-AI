from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from energyforecast.dataset import dataset_bytes, export_dataset, read_verified, observations


class DatasetTests(unittest.TestCase):
    def test_determinism_and_seed_variation(self):
        self.assertEqual(dataset_bytes(42, 14), dataset_bytes(42, 14))
        self.assertNotEqual(dataset_bytes(42, 14)[1], dataset_bytes(43, 14)[1])

    def test_hourly_contract_and_units(self):
        data = list(observations(2026, 14))
        self.assertEqual(len(data), 14*24)
        self.assertEqual(len({row.timestamp for row in data}), len(data))
        self.assertTrue(all(b.timestamp-a.timestamp == timedelta(hours=1)
                            for a, b in zip(data, data[1:])))
        self.assertTrue(all(row.timestamp.utcoffset() == timedelta(0) for row in data))
        self.assertTrue(all(0 < row.energy_wh < 5000 for row in data))

    def test_verified_roundtrip_and_tamper(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "dataset"
            expected = export_dataset(root, 42, 14)
            actual, data = read_verified(root)
            self.assertEqual(expected, actual)
            self.assertEqual(data, list(observations(42, 14)))
            with self.assertRaises(FileExistsError):
                export_dataset(root, 42, 14)
            csv = root / "observations.csv"
            csv.write_bytes(csv.read_bytes() + b"tampered")
            with self.assertRaises(ValueError):
                read_verified(root)

    def test_invalid_parameters(self):
        for seed, days in ((-1, 14), (2**32, 14), (True, 14), (42, 13), (42, 366)):
            with self.assertRaises(ValueError):
                dataset_bytes(seed, days)

    def test_extra_files_and_changed_manifest(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "dataset"
            export_dataset(root, 42, 14)
            extra = root / "extra.txt"
            extra.touch()
            with self.assertRaises(ValueError):
                read_verified(root)
            extra.unlink()
            manifest = root / "manifest.json"
            manifest.write_bytes(manifest.read_bytes().replace(b'"seed":42', b'"seed":43'))
            with self.assertRaises(ValueError):
                read_verified(root)
