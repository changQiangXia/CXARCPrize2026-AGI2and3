"""Tests for the ARC3 top3 success-rate UCB audit."""

from __future__ import annotations

import unittest

from src.audit_arc3_top3_success_ucb import (
    gate_passes,
    rank_actions,
)


class Top3SuccessUCBTests(unittest.TestCase):
    def test_ucb_explores_a_successful_underexplored_action(self) -> None:
        history = [
            ("UP", "noop"),
            ("UP", "hud_only"),
            ("UP", "noop"),
            ("UP", "hud_only"),
            ("DOWN", "gameplay_change"),
        ] * 7
        history.append(("DOWN", "gameplay_change"))
        self.assertEqual(
            rank_actions(history, mode="frequency")[:2],
            ["UP", "DOWN"],
        )
        ranked = rank_actions(history, mode="bayesian_ucb")
        self.assertEqual(ranked[0], "DOWN")
        self.assertNotIn("UP", ranked)

    def test_dominance_gate_keeps_only_stronger_additions(self) -> None:
        stronger = (
            [("DOWN", "gameplay_change")] * 10
            + [("LEFT", "gameplay_change")] * 10
            + [("UP", "gameplay_change")] * 8
            + [("UP", "noop")]
            + [("INTERACT", "gameplay_change")] * 4
        )
        self.assertIn(
            "INTERACT",
            rank_actions(stronger, mode="bayesian_ucb_dominance"),
        )
        weaker = (
            [("RIGHT", "gameplay_change")] * 10
            + [("DOWN", "gameplay_change")] * 8
            + [("DOWN", "noop")]
            + [("UP", "gameplay_change")] * 5
            + [("LEFT", "gameplay_change")] * 2
        )
        self.assertEqual(
            rank_actions(weaker, mode="bayesian_ucb_dominance"),
            rank_actions(weaker, mode="frequency"),
        )

    def test_frequency_gate_is_unchanged_by_treatment_ranking(self) -> None:
        diffuse = [
            ("UP", "gameplay_change"),
            ("DOWN", "gameplay_change"),
            ("LEFT", "gameplay_change"),
            ("RIGHT", "gameplay_change"),
            ("INTERACT", "gameplay_change"),
        ] * 8
        concentrated = [
            ("UP", "gameplay_change"),
            ("UP", "noop"),
            ("DOWN", "gameplay_change"),
            ("LEFT", "noop"),
        ] * 10
        self.assertFalse(gate_passes(diffuse))
        self.assertTrue(gate_passes(concentrated))


if __name__ == "__main__":
    unittest.main()
