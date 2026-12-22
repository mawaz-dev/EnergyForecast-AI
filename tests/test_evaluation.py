from datetime import timedelta
import unittest

from energyforecast.dataset import Observation, START, observations
from energyforecast.evaluation import backtest, metrics
from energyforecast.forecast import METHODS


class EvaluationTests(unittest.TestCase):
    def test_known_metrics_and_zero_actuals(self):
        result = metrics([100, 200, 0], [90, 220, 0])
        self.assertEqual(result["mae_wh"], 10)
        self.assertEqual(result["rmse_wh"], 12.909944)
        self.assertEqual(result["bias_wh"], 3.333333)
        self.assertEqual(result["wape_percent"], 10)
        self.assertEqual(result["mape_percent"], 10)
        self.assertEqual(result["mape_observations"], 2)
        self.assertIsNone(metrics([0], [1])["wape_percent"])
        self.assertIsNone(metrics([0], [1])["mape_percent"])

    def test_disjoint_matched_targets_and_aggregate_evidence(self):
        rows = list(observations(42, 14))
        report = backtest(rows, initial_hours=168, horizon=24, stride=48)
        self.assertEqual(report["scored_hours_per_method"], 96)
        targets = None
        for method in METHODS:
            block = report["methods"][method]
            evidence = block["predictions"]
            current = [row["timestamp_utc"] for row in evidence]
            self.assertEqual(len(set(current)), 96)
            self.assertTrue(all(row["origin_utc"] < row["timestamp_utc"] for row in evidence))
            if targets is not None:
                self.assertEqual(current, targets)
            targets = current
            self.assertEqual(block["overall"], metrics(
                [row["actual_energy_wh"] for row in evidence],
                [row["predicted_energy_wh"] for row in evidence]))
            self.assertTrue(all(row["observations"] == 4 for row in block["by_lead_hours"].values()))

    def test_future_changes_affect_scores_not_first_window_predictions(self):
        rows = [Observation(START+timedelta(hours=i), 200, i+100) for i in range(240)]
        changed = rows[:168]+[Observation(row.timestamp, 200, 9999) for row in rows[168:]]
        before = backtest(rows, 168, 24)
        after = backtest(changed, 168, 24)
        for method in METHODS:
            a, b = (r["methods"][method]["predictions"][:24] for r in (before, after))
            self.assertEqual([row["predicted_energy_wh"] for row in a],
                             [row["predicted_energy_wh"] for row in b])
            self.assertNotEqual([row["actual_energy_wh"] for row in a],
                                [row["actual_energy_wh"] for row in b])

    def test_invalid_design(self):
        rows = list(observations(42, 14))
        for kwargs in ({"initial_hours": 167}, {"horizon": 0}, {"horizon": 24, "stride": 12},
                       {"initial_hours": 330}, {"methods": ["persistence"]*2}):
            with self.assertRaises(ValueError):
                backtest(rows, **kwargs)
        with self.assertRaises(ValueError):
            metrics([1, 2], [1])
