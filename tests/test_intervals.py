from datetime import timedelta
import unittest

from energyforecast.dataset import Observation, START, observations
from energyforecast.intervals import interval_bounds, interval_metrics, interval_study, residual_radius


class IntervalTests(unittest.TestCase):
    def test_residual_rank_and_nonnegative_bounds(self):
        self.assertEqual(residual_radius(list(range(1, 20)), 90), 18)
        self.assertEqual(residual_radius([4, 1, 3, 2], 50), 3)
        self.assertEqual(interval_bounds(10, 20), (0, 30))
        with self.assertRaises(ValueError):
            residual_radius([1, 2, 3], 90)
        with self.assertRaises(ValueError):
            residual_radius([1]*20, 99)

    def test_interval_metrics_known_example(self):
        rows = [{"lower_wh": 10, "upper_wh": 30, "actual_energy_wh": actual}
                for actual in (5, 30, 35, 20)]
        scores = interval_metrics(rows, 90)
        self.assertEqual(scores["coverage_percent"], 50)
        self.assertEqual(scores["covered"], 2)
        self.assertEqual(scores["below_interval"], 1)
        self.assertEqual(scores["above_interval"], 1)
        self.assertEqual(scores["mean_width_wh"], 20)
        self.assertEqual(scores["mean_interval_score_wh"], 70)

    def test_disjoint_splits_frozen_radii_and_coverage(self):
        rows = list(observations(22, 30))
        train, calibration, horizon = 336, 240, 24
        report = interval_study(rows, train, calibration, horizon, 80)
        self.assertLess(report["training_end_utc"], report["calibration_start_utc"])
        self.assertLess(report["calibration_end_utc"], report["test_start_utc"])
        self.assertEqual(len(report["calibration_records"]), 240)
        self.assertEqual(len(report["test_records"]), 144)
        self.assertEqual(report["overall"]["observations"], 144)
        for lead in range(1, 25):
            group = report["by_lead_hours"][str(lead)]
            residual = [r["absolute_error_wh"] for r in report["calibration_records"] if r["lead_hours"] == lead]
            self.assertEqual(group["radius_wh"], residual_radius(residual, 80))
            self.assertEqual(group["observations"], 6)
        actual_covered = sum(r["lower_wh"] <= r["actual_energy_wh"] <= r["upper_wh"] for r in report["test_records"])
        self.assertEqual(report["overall"]["covered"], actual_covered)
        # Perturb only test observations: calibration evidence and radii are invariant.
        cutoff = train+calibration
        changed = rows[:cutoff]+[Observation(r.timestamp, 0, r.energy_wh+999) for r in rows[cutoff:]]
        other = interval_study(changed, train, calibration, horizon, 80)
        self.assertEqual(report["calibration_records"], other["calibration_records"])
        self.assertEqual([g["radius_wh"] for g in report["by_lead_hours"].values()],
                         [g["radius_wh"] for g in other["by_lead_hours"].values()])
        self.assertEqual([(r["lower_wh"],r["upper_wh"]) for r in report["test_records"][:24]],
                         [(r["lower_wh"],r["upper_wh"]) for r in other["test_records"][:24]])

    def test_invalid_design(self):
        rows = list(observations(22, 30))
        for train, calibration, horizon, coverage in (
            (335, 240, 24, 80), (336, 241, 24, 80), (336, 24, 24, 90),
            (336, 400, 24, 80), (336, 240, 0, 80),
        ):
            with self.assertRaises(ValueError):
                interval_study(rows, train, calibration, horizon, coverage)
