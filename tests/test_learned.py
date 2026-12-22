from datetime import timedelta
from math import isfinite
import unittest

from energyforecast.dataset import Observation, START, observations
from energyforecast.forecast import forecast_prefix
from energyforecast.learned import FEATURES, fit, predict


class LearnedTests(unittest.TestCase):
    def test_repeatable_fit_and_forecast(self):
        rows = list(observations(2026, 14))
        model = fit(rows)
        self.assertEqual(model, fit(rows))
        self.assertEqual(len(model.coefficients), len(FEATURES))
        self.assertTrue(all(isfinite(x) for x in model.coefficients))
        result = predict(model, rows, 168)
        self.assertEqual(len(result["predictions"]), 168)
        self.assertTrue(all(row["predicted_energy_wh"] >= 0 for row in result["predictions"]))

    def test_constant_load(self):
        rows = [Observation(START+timedelta(hours=i), 0, 1700) for i in range(336)]
        self.assertEqual({p["predicted_energy_wh"] for p in predict(fit(rows), rows, 168)["predictions"]},
                         {1700})

    def test_future_rows_and_temperature_not_used(self):
        rows = list(observations(7, 21))
        cutoff = 336
        changed = rows[:cutoff] + [Observation(row.timestamp, 9999, 999999) for row in rows[cutoff:]]
        self.assertEqual(forecast_prefix(rows, cutoff, 168, "ridge_weekly"),
                         forecast_prefix(changed, cutoff, 168, "ridge_weekly"))
        altered_temp = [Observation(row.timestamp, 9999, row.energy_wh) for row in rows[:cutoff]]
        self.assertEqual(fit(rows[:cutoff]), fit(altered_temp))

    def test_provenance_and_invalid_parameters(self):
        rows = list(observations(7, 15))
        model = fit(rows[:336])
        updated = predict(model, rows, 24)
        self.assertEqual(updated["training_hours"], 336)
        modified = list(rows)
        modified[0] = Observation(rows[0].timestamp, 200, rows[0].energy_wh+1)
        with self.assertRaises(ValueError):
            predict(model, modified, 24)
        with self.assertRaises(ValueError):
            fit(rows[:335])
        with self.assertRaises(ValueError):
            fit(rows, float("nan"))
        with self.assertRaises(ValueError):
            predict(model, rows, 169)
