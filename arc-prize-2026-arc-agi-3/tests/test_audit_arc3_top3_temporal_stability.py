"""Tests for ARC3 top3 temporal-stability ranking."""

from __future__ import annotations

import unittest

from src.audit_arc3_top3_temporal_stability import rank_levels


class Top3TemporalStabilityTests(unittest.TestCase):
    def test_unweighted_frequency_keeps_global_majority(self) -> None:
        levels = [
            ["UP", "UP", "UP", "UP", "UP"],
            ["DOWN", "DOWN", "DOWN"],
        ]
        self.assertEqual(rank_levels(levels, "frequency")[:2], ["UP", "DOWN"])

    def test_level_decay_favors_recent_level(self) -> None:
        levels = [
            ["UP", "UP", "UP", "UP", "UP"],
            ["DOWN", "DOWN", "DOWN"],
        ]
        self.assertEqual(
            rank_levels(levels, "level_decay:0.5")[0],
            "DOWN",
        )

    def test_action_decay_suppresses_old_history(self) -> None:
        levels = [
            ["UP", "UP", "UP", "UP"],
            ["DOWN", "DOWN"],
        ]
        self.assertEqual(
            rank_levels(levels, "action_decay:1")[0],
            "DOWN",
        )


if __name__ == "__main__":
    unittest.main()
