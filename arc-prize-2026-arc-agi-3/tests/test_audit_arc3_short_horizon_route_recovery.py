from __future__ import annotations

import unittest
from types import SimpleNamespace

import numpy as np

from src.audit_arc3_short_horizon_route_recovery import (
    _candidate_features,
    _changed_features,
    _structural_logical_digest,
)


class ChangedFeatureTests(unittest.TestCase):
    def test_no_change_has_zero_effect(self) -> None:
        board = np.zeros((8, 8), dtype=np.int16)
        features = _changed_features(board, board)
        self.assertEqual(features[0], 0.0)
        self.assertEqual(features[1], 0.0)
        self.assertEqual(features[4], 0.0)

    def test_interior_and_border_changes_are_distinct(self) -> None:
        before = np.zeros((8, 8), dtype=np.int16)
        interior = before.copy()
        interior[4, 4] = 1
        border = before.copy()
        border[0, 0] = 1
        interior_features = _changed_features(before, interior)
        border_features = _changed_features(before, border)
        self.assertEqual(interior_features[4], 1.0)
        self.assertEqual(border_features[4], 0.0)
        self.assertGreater(border_features[3], interior_features[3])


class StructuralDigestTests(unittest.TestCase):
    def test_ignores_runtime_counters_and_detects_durable_change(self) -> None:
        left = SimpleNamespace(
            _action_count=1,
            _state="NOT_FINISHED",
            durable={"board": np.array([[1, 2]])},
        )
        right = SimpleNamespace(
            _action_count=9,
            _state="WIN",
            durable={"board": np.array([[1, 2]])},
        )
        self.assertEqual(
            _structural_logical_digest(left),
            _structural_logical_digest(right),
        )
        right.durable["board"][0, 0] = 7
        self.assertNotEqual(
            _structural_logical_digest(left),
            _structural_logical_digest(right),
        )


class CandidateFeatureTests(unittest.TestCase):
    def test_candidate_features_do_not_require_executing_the_action(self) -> None:
        class Frame:
            step = 1
            level = 1
            shape = (8, 8)
            ascii = "\n".join("B" * 8 for _ in range(8))
            segmentation = {"nodes": [], "adjacency_list": []}

        class Cell:
            def render(self, _sprites):
                return np.zeros((8, 8), dtype=np.int16)

        class SpriteSet:
            def get_sprites(self):
                return []

        class Level:
            def get_sprites(self):
                return []

        class Game:
            camera = Cell()
            current_level = Level()
            _score = 0
            _current_level_index = 0
            _state = "NOT_FINISHED"

            def perform_action(self, *_args, **_kwargs):
                raise AssertionError("pre-action features must not execute")

        features, metadata = _candidate_features(Game(), "UP", [3, 4])
        self.assertEqual(len(features), 14)
        self.assertTrue(metadata["pre_action_only"])


if __name__ == "__main__":
    unittest.main()
