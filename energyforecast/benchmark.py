"""Measure native and Python sufficient-statistics kernels on matched evidence."""
import argparse
import json
from pathlib import Path
import subprocess
from time import perf_counter_ns

from energyforecast.dataset import read_verified
from energyforecast.evaluation import backtest, metrics

KEYS = ("absolute_error_wh", "squared_error_wh2", "signed_error_wh", "actual_total_wh")


def calculate(rows):
    absolute = squared = signed = actual_total = 0
    for actual, predicted in rows:
        error = predicted-actual
        absolute += abs(error)
        squared += error*error
        signed += error
        actual_total += actual
    return absolute, squared, signed, actual_total


def benchmark(binary, directory, repeats=500):
    if type(repeats) is not int or not 1 <= repeats <= 10000:
        raise ValueError("Repetitions must be 1–10000")
    manifest, observations = read_verified(directory)
    study = backtest(observations, horizon=24, methods=("seasonal168",))
    evidence = study["methods"]["seasonal168"]["predictions"]
    rows = [(r["actual_energy_wh"], r["predicted_energy_wh"]) for r in evidence]
    if not 1 <= len(rows) <= 8760 or any(not 0 <= n <= 1000000 for pair in rows for n in pair):
        raise ValueError("Evidence exceeds benchmark integer bounds")
    expected = calculate(rows)
    assert expected == tuple(metrics([a for a, _ in rows], [p for _, p in rows])[key] for key in KEYS)
    text = f"{len(rows)} {repeats}\n" + "".join(f"{a} {p}\n" for a, p in rows)
    result = subprocess.run([str(Path(binary).resolve())], input=text, text=True,
                            capture_output=True, check=True, timeout=60)
    native = json.loads(result.stdout)
    if tuple(native[k] for k in KEYS) != expected:
        raise ValueError("Native/Python statistics mismatch")
    checksum = 0
    start = perf_counter_ns()
    for i in range(repeats):
        a, b, c, d = calculate(rows)
        checksum ^= a ^ b ^ c ^ d
        index = i % len(rows)
        rows[0], rows[index] = rows[index], rows[0]
    python_ns = perf_counter_ns()-start
    if native["checksum"] != checksum or native["elapsed_ns"] < 0:
        raise ValueError("Native benchmark checksum/timing invalid")
    return {"rows": len(rows), "repetitions": repeats, "parity": True,
            "dataset_sha256": manifest["files"]["observations.csv"]["sha256"],
            "method": "seasonal168", "totals": dict(zip(KEYS, expected)),
            "python_kernel_ns": python_ns, "cpp_kernel_ns": native["elapsed_ns"],
            "note": "Single-process kernel timing only; excludes parsing and process startup. Not an end-to-end speedup."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary")
    parser.add_argument("directory")
    parser.add_argument("--repeats", type=int, default=500)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.binary, args.directory, args.repeats), indent=2))


if __name__ == "__main__":
    main()
