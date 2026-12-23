from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from energyforecast.dataset import dataset_bytes, export_dataset
from energyforecast.external import import_csv, parse_csv, read_dataset
from energyforecast.forecast import forecast


class ExternalTests(unittest.TestCase):
    def test_import_and_tamper(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "meter.csv"
            source.write_bytes(dataset_bytes(7, 14)[1])
            out = Path(tmp) / "imported"
            manifest = import_csv(source, out, "Synthetic CSV test fixture")
            verified, rows = read_dataset(out)
            self.assertEqual(manifest, verified)
            self.assertEqual(verified["provenance"], "external_unverified")
            self.assertFalse(verified["synthetic_only"])
            self.assertEqual(len(forecast(rows)["predictions"]), 24)
            with self.assertRaises(FileExistsError):
                import_csv(source, out, "again")
            (out / "observations.csv").write_bytes(source.read_bytes().replace(b'2025-01-06T00:00:00Z,', b'2025-01-05T00:00:00Z,', 1))
            with self.assertRaises(ValueError):
                read_dataset(out)

    def test_invalid_csv(self):
        header = b"timestamp_utc,temperature_tenths_c,energy_wh\n"
        first = b"2025-01-06T00:00:00Z,123,456\n"
        for raw in (b"wrong\n", header, header + first + first,
                    header + first + b"2025-01-06T02:00:00Z,123,456\n",
                    header + first.replace(b",456", b",-1"),
                    header + first.replace(b",123", b",999"),
                    header + first.replace(b"00:00:00", b"00:30:00")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_csv(raw)

    def test_synthetic_still_replays(self):
        with TemporaryDirectory() as tmp:
            expected = export_dataset(Path(tmp) / "syn", 1, 14)
            self.assertEqual(expected, read_dataset(Path(tmp) / "syn")[0])
