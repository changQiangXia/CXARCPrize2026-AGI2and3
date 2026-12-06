from __future__ import annotations

import unittest

import numpy as np

from src.audit_arc3_production_completion_hazard import _state_features


class CompletionHazardFeatureTests(unittest.TestCase):
    def test_features_are_pre_action_and_fixed_length(self) -> None:
        frames = [np.zeros((8, 8), dtype=np.int16) for _ in range(4)]
        actions = ["UP", "LEFT", "RIGHT"]
        baseline, rich = _state_features(
            frames=frames,
            actions=actions,
            index=3,
            score=1,
            level=2,
            actions_since_progress=3,
            resets=1,
            attempts=2,
            level_start=0,
        )
        self.assertEqual(len(baseline), 4)
        self.assertGreater(len(rich), len(baseline))
        self.assertEqual(baseline[0], 0.1)
        self.assertEqual(baseline[1], 0.2)

    def test_noop_history_is_reported(self) -> None:
        frames = [np.zeros((8, 8), dtype=np.int16) for _ in range(4)]
        _, rich = _state_features(
            frames=frames,
            actions=["UP", "UP", "UP"],
            index=3,
            score=0,
            level=1,
            actions_since_progress=3,
            resets=0,
            attempts=1,
            level_start=0,
        )
        self.assertEqual(rich[8], 1.0)


if __name__ == "__main__":
    unittest.main()
