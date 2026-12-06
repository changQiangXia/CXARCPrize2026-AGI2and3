"""Tests for static goal-boundary feature feasibility."""

from __future__ import annotations

import unittest

import numpy as np

from src.audit_arc3_goal_boundary_features import (
    auc_score,
    fit_logistic,
    frame_features,
    predict_logistic,
)


class GoalBoundaryFeatureTests(unittest.TestCase):
    def test_frame_features_are_finite_and_stable(self) -> None:
        grid = [[0] * 8 for _ in range(8)]
        grid[3][3] = 4
        features = frame_features(grid)
        self.assertTrue(all(np.isfinite(features)))
        self.assertEqual(features, frame_features(grid))
        self.assertGreater(len(features), 20)

    def test_logistic_learns_separable_signal(self) -> None:
        features = np.asarray(
            [[0.0], [0.1], [0.2], [1.0], [1.1], [1.2]],
            dtype=float,
        )
        labels = np.asarray([0, 0, 0, 1, 1, 1], dtype=float)
        weights, mean, scale, bias = fit_logistic(
            features,
            labels,
            iterations=600,
        )
        predictions = predict_logistic(
            features,
            weights,
            mean,
            scale,
            bias,
        )
        self.assertGreater(
            predictions[-1],
            predictions[0],
        )

    def test_auc_handles_ties(self) -> None:
        self.assertEqual(
            auc_score([0, 1], [0.5, 0.5]),
            0.5,
        )
        self.assertEqual(
            auc_score([0, 1], [0.1, 0.9]),
            1.0,
        )


if __name__ == "__main__":
    unittest.main()
