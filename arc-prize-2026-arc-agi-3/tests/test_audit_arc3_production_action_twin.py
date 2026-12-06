from __future__ import annotations

import unittest

import numpy as np

from src.audit_arc3_production_action_twin import (
    _duplicate_signature,
    _history_features,
)


class ProductionTwinTests(unittest.TestCase):
    def test_duplicate_signature_tracks_board_level_history_and_actions(self) -> None:
        board = np.zeros((8, 8), dtype=np.int16)
        first = _duplicate_signature(board, 1, ["UP"], ["UP", "LEFT"])
        second = _duplicate_signature(board, 1, ["UP"], ["LEFT", "UP"])
        self.assertEqual(first, second)
        changed = _duplicate_signature(board, 2, ["UP"], ["UP", "LEFT"])
        self.assertNotEqual(first, changed)

    def test_history_features_do_not_require_target_execution(self) -> None:
        frames = [np.zeros((8, 8), dtype=np.int16) for _ in range(4)]
        actions = ["", "UP", "LEFT", "RIGHT"]
        event = {"level": 2, "score": 1}
        features = _history_features(
            frames,
            actions,
            3,
            ["UP", "DOWN", "LEFT", "RIGHT", "SPACE"],
            event,
        )
        self.assertIsInstance(features[0], float)
        self.assertEqual(len(features), 43)


if __name__ == "__main__":
    unittest.main()
