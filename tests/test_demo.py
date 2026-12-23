import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree

from energyforecast.demo import build
from energyforecast.store import list_runs


class DemoTests(unittest.TestCase):
    def test_repeatable_runs_and_summary(self):
        with TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a", Path(tmp)/"b"
            first, second = build(a), build(b)
            self.assertEqual(first, second)
            chart = (a/"interval-preview.svg").read_bytes()
            self.assertEqual(chart, (b/"interval-preview.svg").read_bytes())
            self.assertTrue(ElementTree.fromstring(chart).tag.endswith("svg"))
            self.assertIn(b"82.1% observed coverage", chart)
            self.assertEqual((a/"summary.json").read_bytes(), (b/"summary.json").read_bytes())
            self.assertEqual(json.loads((a/"summary.json").read_bytes()), first)
            self.assertEqual({r["kind"] for r in list_runs(a/"runs.db")}, {"backtest", "interval"})
            self.assertEqual(first["nominal_coverage_percent"], 90)
            with self.assertRaises(FileExistsError):
                build(a)
