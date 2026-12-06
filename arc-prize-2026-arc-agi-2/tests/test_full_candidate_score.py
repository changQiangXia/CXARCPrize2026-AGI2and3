"""Tests for exact task-weighted local candidate scoring."""

from __future__ import annotations

import unittest

import numpy as np

from src.evaluate_full_local_candidate import (
    paired_task_bootstrap,
    score_results,
)


class FullCandidateScoreTests(unittest.TestCase):
    def test_multi_output_task_is_weighted_per_output(self) -> None:
        solutions = {
            "multi": [[[1]], [[2]]],
            "single": [[[3]]],
        }
        results = {
            "multi_0": [np.asarray([[1]])],
            "multi_1": [np.asarray([[0]])],
            "single_0": [np.asarray([[3]])],
        }
        report = score_results(results, solutions)
        self.assertAlmostEqual(report["task_units"], 1.5)
        self.assertAlmostEqual(report["percentage"], 75.0)
        self.assertEqual(report["solved_tasks"], 1)
        self.assertEqual(report["partially_solved_tasks"], 1)

    def test_paired_bootstrap_reports_positive_task_gain(self) -> None:
        primary = {"a": 0.0, "b": 1.0}
        selected = {"a": 1.0, "b": 1.0}
        report = paired_task_bootstrap(
            primary,
            selected,
            iterations=1000,
        )
        self.assertAlmostEqual(report["delta_points"], 50.0)
        self.assertEqual(report["tasks_gained"], 1)
        self.assertEqual(report["tasks_lost"], 0)
        self.assertGreater(report["probability_delta_positive"], 0.7)


if __name__ == "__main__":
    unittest.main()
