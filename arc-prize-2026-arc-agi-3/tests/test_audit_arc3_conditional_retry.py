"""Tests for the conditional level-1 retry audit helpers."""

from __future__ import annotations

import unittest

import numpy as np

from src.audit_arc3_conditional_retry import (
    THRESHOLD,
    _visible_effect,
    action_history_features,
)


class ConditionalRetryAuditTests(unittest.TestCase):
    def test_action_history_features_detect_a_repeated_tail(self) -> None:
        history = [
            {
                "action": {"id": "ACTION1", "data": {}},
                "generated_tokens": 0,
            }
            for _ in range(THRESHOLD)
        ]
        features = action_history_features({"history": history})
        self.assertEqual(features["history_actions"], THRESHOLD)
        self.assertEqual(features["repeat20"], 1.0)
        self.assertEqual(features["unique20"], 0.05)
        self.assertEqual(features["longest20"], 20)
        self.assertEqual(features["zero_token20"], 1.0)

    def test_visible_effect_classifies_noop_and_border_hud(self) -> None:
        grid = np.zeros((4, 4), dtype=np.int16)
        self.assertEqual(_visible_effect(grid, grid.copy()), "noop")
        border = grid.copy()
        border[0, 0] = 1
        self.assertEqual(_visible_effect(grid, border), "border_only")

    def test_visible_effect_classifies_gameplay_changes(self) -> None:
        grid = np.zeros((4, 4), dtype=np.int16)
        local = grid.copy()
        local[1, 1] = 1
        self.assertEqual(_visible_effect(grid, local), "local_change")
        global_change = grid.copy()
        global_change[1, 1] = 1
        global_change[2, 2] = 1
        global_change[0, 1] = 1
        global_change[0, 2] = 1
        global_change[1, 2] = 1
        self.assertEqual(
            _visible_effect(grid, global_change),
            "global_change",
        )


if __name__ == "__main__":
    unittest.main()
