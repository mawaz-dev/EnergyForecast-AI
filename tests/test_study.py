import unittest
from energyforecast.dataset import canonical
from energyforecast.study import study, paired_windows, markdown
from energyforecast.forecast import ALL_METHODS


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.params = ((7, 8), (12, 24), 16, 336)
        cls.result = study(*cls.params)

    def test_matched_pooled_metrics(self):
        result = self.result
        self.assertEqual(len(set(result["dataset_sha256_by_seed"].values())), 2)
        for horizon in result["horizons"]:
            block = result["results"][str(horizon)]
            for method in ALL_METHODS:
                row = block["methods"][method]
                scores = [case[method]["metrics"] for case in block["cases"].values()]
                pooled = row["pooled_metrics"]
                self.assertEqual(pooled["observations"], 96)
                self.assertEqual(pooled["absolute_error_wh"], sum(s["absolute_error_wh"] for s in scores))
                counts = row["paired_windows"]
                self.assertEqual(counts["wins"] + counts["ties"] + counts["losses"], 96//horizon)
            self.assertEqual(block["methods"]["seasonal168"]["paired_windows"]["ties"], 96//horizon)

    def test_reproducible(self):
        self.assertEqual(canonical(self.result), canonical(study(*self.params)))
        self.assertIn("not a confidence interval", markdown(self.result))

    def test_invalid_study(self):
        for parameters in (((1, 1), (12,), 16, 336), ((1,), (13,), 16, 336),
                           ((1,), (0,), 16, 336), ((1,), (12,), 16, 300)):
            with self.assertRaises(ValueError):
                study(*parameters)

    def test_paired_windows_rejects_unmatched_actuals(self):
        row = {"origin_utc": "2025-01-01T00:00:00Z", "timestamp_utc": "2025-01-01T01:00:00Z",
               "lead_hours": 1, "actual_energy_wh": 100, "predicted_energy_wh": 104}
        result = paired_windows([{**row, "predicted_energy_wh": 101}], [row], 1)
        self.assertEqual(result["wins"], 1)
        self.assertEqual(result["mean_mae_gain_wh"], 3)
        with self.assertRaises(ValueError):
            paired_windows([{**row, "actual_energy_wh": 101}], [row], 1)
        with self.assertRaises(ValueError):
            paired_windows([row, row], [row, row], 1)
