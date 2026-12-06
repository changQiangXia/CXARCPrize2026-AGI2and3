from __future__ import annotations

import unittest

import numpy as np

from src.audit_arc3_route_recovery_rich_features import (
    component_features,
    recent_history_features,
    transition_features,
)


class RichFeatureTests(unittest.TestCase):
    def test_component_features_are_fixed_length_and_detect_symmetry(self) -> None:
        board = np.zeros((8, 8), dtype=np.int16)
        board[2:4, 2:4] = 1
        board[-4:-2, -4:-2] = 1
        features = component_features(board)
        self.assertEqual(len(features), 20)
        self.assertEqual(features[17], 1.0)

    def test_transition_features_distinguish_hud_and_interior(self) -> None:
        before = np.zeros((8, 8), dtype=np.int16)
        border = before.copy()
        border[0, 0] = 1
        interior = before.copy()
        interior[4, 4] = 1
        self.assertEqual(transition_features(before, border)["hud_only"], 1.0)
        self.assertEqual(
            transition_features(before, interior)["hud_only"],
            0.0,
        )

    def test_recent_history_uses_only_prior_frames_and_candidate(self) -> None:
        frames = [np.zeros((8, 8), dtype=np.int16) for _ in range(4)]
        frames[1][4, 4] = 1
        frames[2][4, 4] = 1
        actions = ["", "UP", "DOWN", "RIGHT"]
        features = recent_history_features(frames, actions, 2, "RIGHT")
        self.assertEqual(len(features), 20)
        self.assertEqual(features[0], 1.0)


if __name__ == "__main__":
    unittest.main()
