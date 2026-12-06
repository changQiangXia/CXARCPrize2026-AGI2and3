"""Tests for the selective counterfactual tree prior."""

from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from src.arc3_counterfactual_effect_trees import (
    CounterfactualEffectTreeModel,
    control_effect_probabilities,
)


ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "arc3_counterfactual_effect_extratrees_v1.json"


class CounterfactualEffectTreeTests(unittest.TestCase):
    def test_exported_probabilities_are_bounded(self) -> None:
        model = CounterfactualEffectTreeModel.load(MODEL)
        board = np.zeros((64, 64), dtype=np.int16)
        board[8:12, 8:12] = 4
        values = control_effect_probabilities(
            model,
            board,
            [1, 2, 3, 4, 5],
            [1, 2, 1],
        )
        self.assertEqual(set(values), {1, 2, 3, 4, 5})
        self.assertTrue(all(0.0 <= value <= 1.0 for value in values.values()))

    def test_empty_action_set_returns_empty_mapping(self) -> None:
        model = CounterfactualEffectTreeModel.load(MODEL)
        self.assertEqual(
            control_effect_probabilities(
                model,
                np.zeros((64, 64), dtype=np.int16),
                [],
                [],
            ),
            {},
        )


if __name__ == "__main__":
    unittest.main()
