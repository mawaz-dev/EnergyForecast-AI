from datetime import timedelta
import unittest

from energyforecast.dataset import Observation, START, timestamp
from energyforecast.forecast import forecast, forecast_prefix, METHODS


def sequence(n, start=START):
    return [Observation(start+timedelta(hours=i), 200, i+1) for i in range(n)]


class ForecastTests(unittest.TestCase):
    def test_persistence_and_timestamps(self):
        history = sequence(48)
        result = forecast(history, 3, "persistence")
        self.assertEqual([row["predicted_energy_wh"] for row in result["predictions"]], [48]*3)
        self.assertEqual(result["predictions"][0]["timestamp_utc"], timestamp(START+timedelta(hours=48)))
        self.assertEqual(result["predictions"][-1]["lead_hours"], 3)

    def test_daily_and_weekly_repeat_exact_observed_period(self):
        rows = sequence(336)
        daily = forecast(rows, 48, "seasonal24")["predictions"]
        self.assertEqual([p["predicted_energy_wh"] for p in daily], list(range(313, 337))*2)
        weekly = forecast(rows, 168, "seasonal168")["predictions"]
        self.assertEqual([p["predicted_energy_wh"] for p in weekly], list(range(169, 337)))

    def test_hour_of_week_mean(self):
        result = forecast(sequence(336), 2, "hour_of_week_mean")
        self.assertEqual([p["predicted_energy_wh"] for p in result["predictions"]], [85, 86])

    def test_future_observations_cannot_influence_forecast(self):
        original = sequence(240)
        changed = original[:168] + [
            Observation(row.timestamp, -999, 999999) for row in original[168:]
        ]
        for method in METHODS:
            self.assertEqual(forecast_prefix(original, 168, 48, method),
                             forecast_prefix(changed, 168, 48, method))

    def test_invalid_history_horizon_and_method(self):
        rows = sequence(168)
        for h in (0, 169, True):
            with self.assertRaises(ValueError):
                forecast(rows, h, "persistence")
        for method in ("seasonal168", "hour_of_week_mean"):
            with self.assertRaises(ValueError):
                forecast(rows[:167], 1, method)
        with self.assertRaises(ValueError):
            forecast(rows, 1, "unknown")
        with self.assertRaises(ValueError):
            forecast(rows[:5]+rows[6:], 1, "persistence")
        with self.assertRaises(ValueError):
            forecast_prefix(rows, len(rows)+1)
