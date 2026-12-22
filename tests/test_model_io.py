from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from energyforecast.dataset import canonical, observations
from energyforecast.learned import fit, predict
from energyforecast.model_io import decode, envelope, read_model, write_model


class ModelIOTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(observations(2026, 15))
        cls.model = fit(cls.rows[:336])

    def test_roundtrip_and_exact_inference(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "model.json"
            value = write_model(path, self.model)
            loaded, digest = read_model(path)
            self.assertEqual(digest, value["sha256"])
            self.assertEqual(loaded, self.model)
            self.assertEqual(predict(loaded, self.rows, 168), predict(self.model, self.rows, 168))
            with self.assertRaises(FileExistsError):
                write_model(path, self.model)
            with self.assertRaises(ValueError):
                predict(loaded, list(observations(2027, 15)))

    def test_hash_tampering_detected(self):
        value = envelope(self.model)
        value["model"]["coefficients"][0] += 1
        with self.assertRaises(ValueError):
            decode(value)

    def test_rehashed_but_invalid_schema(self):
        original = envelope(self.model)
        for field, replacement in (("features", ["arbitrary"]), ("schema_version", 2),
                                   ("coefficients", [True]*len(self.model.coefficients)),
                                   ("target_unit", "W"), ("alpha", -1)):
            value = deepcopy(original)
            value["model"][field] = replacement
            value["sha256"] = sha256(canonical(value["model"])).hexdigest()
            with self.assertRaises(ValueError):
                decode(value)
        value = deepcopy(original)
        value["model"]["training"]["hours"] += 1
        value["sha256"] = sha256(canonical(value["model"])).hexdigest()
        with self.assertRaises(ValueError):
            decode(value)

    def test_noncanonical_malformed_and_large(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "model.json"
            write_model(path, self.model)
            path.write_bytes(path.read_bytes()+b" ")
            with self.assertRaises(ValueError):
                read_model(path)
            for raw in (b"{", b"\xff", b"[" * 1200, b"x" * 32769):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    read_model(path)
