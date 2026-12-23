import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from energyforecast.benchmark import benchmark, calculate
from energyforecast.dataset import export_dataset


class BenchmarkTests(unittest.TestCase):
    def test_statistics(self):
        self.assertEqual(calculate([(0, 4), (5, 2), (10, 10)]), (7, 25, 1, 15))

    @unittest.skipUnless(shutil.which("g++"), "C++ compiler unavailable")
    def test_native_parity_and_bounds(self):
        with TemporaryDirectory() as tmp:
            binary, data = Path(tmp)/"metrics", Path(tmp)/"data"
            source = Path(__file__).resolve().parents[1]/"native"/"metrics.cpp"
            subprocess.run(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", str(source), "-o", str(binary)], check=True)
            export_dataset(data, 7, 14)
            result = benchmark(binary, data, 3)
            self.assertTrue(result["parity"])
            self.assertGreater(result["rows"], 0)
            self.assertGreaterEqual(result["cpp_kernel_ns"], 0)
            rejected = subprocess.run([str(binary)], input="1 1\n-1 3\n", text=True, capture_output=True)
            self.assertEqual(rejected.returncode, 2)
