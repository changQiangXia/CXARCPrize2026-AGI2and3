"""Tests for game-disjoint ARC3 preference dataset construction."""

from __future__ import annotations

import unittest

from src.build_arc3_goal_preference_dataset import (
    VALIDATION_GAMES,
    game_split,
)


class GoalPreferenceDatasetTests(unittest.TestCase):
    def test_split_is_deterministic_and_game_disjoint(self) -> None:
        games = [f"g{index:02d}" for index in range(25)]
        first = game_split(games)
        second = game_split(list(reversed(games)))
        self.assertEqual(first, second)
        self.assertEqual(
            sum(value == "validation" for value in first.values()),
            VALIDATION_GAMES,
        )
        self.assertEqual(set(first), set(games))
        self.assertFalse(
            {
                game
                for game, value in first.items()
                if value == "train"
            }
            & {
                game
                for game, value in first.items()
                if value == "validation"
            }
        )


if __name__ == "__main__":
    unittest.main()
