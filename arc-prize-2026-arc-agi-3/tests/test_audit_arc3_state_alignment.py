"""Tests for pure state-alignment audit helpers."""

from __future__ import annotations

import unittest

import numpy as np

from src.audit_arc3_state_alignment import (
    aggregate_game_summaries,
    analyze_traces,
    checkpoint_features,
    state_hash,
    transition_effect,
)


class StateAlignmentAuditTests(unittest.TestCase):
    def test_state_hash_ignores_the_border(self) -> None:
        first = np.zeros((4, 4), dtype=np.int16)
        second = first.copy()
        second[0, 0] = 9
        self.assertEqual(state_hash(first), state_hash(second))

    def test_transition_effect_distinguishes_hud_from_gameplay(self) -> None:
        grid = np.zeros((4, 4), dtype=np.int16)
        hud = grid.copy()
        hud[0, 0] = 1
        self.assertEqual(transition_effect(grid, hud), "border_only")
        gameplay = grid.copy()
        gameplay[1, 1] = 1
        self.assertEqual(
            transition_effect(grid, gameplay),
            "local_change",
        )

    def test_checkpoint_features_capture_a_stagnant_tail(self) -> None:
        features = checkpoint_features(
            ["s"] * 141,
            ["noop"] * 140,
            ["ACTION5:{}"] * 140,
        )
        self.assertEqual(features["noop_hud20"], 1.0)
        self.assertEqual(features["effective_change20"], 0.0)
        self.assertEqual(features["unique_state20"], 0.05)
        self.assertEqual(features["repeat_action20"], 1.0)

    def test_first_divergence_uses_the_shared_state_prefix(self) -> None:
        traces = [
            {
                "completed": True,
                "start": "s0",
                "states": ["s0", "s1", "s2"],
                "actions": ["ACTION1:{}", "ACTION2:{}"],
            },
            {
                "completed": False,
                "start": "s0",
                "states": ["s0", "s1", "f2"],
                "actions": ["ACTION1:{}", "ACTION3:{}"],
            },
        ]
        summary = analyze_traces(traces)
        self.assertEqual(summary["matched_pairs"], 1)
        self.assertEqual(summary["divergence_pairs"], 1)
        self.assertEqual(summary["within_2_actions"], 1)
        self.assertEqual(summary["same_action_type_pairs"], 0)
        self.assertEqual(
            summary["failure_later_tries_winning_type_pairs"],
            0,
        )
        self.assertEqual(
            summary["context_support"]["0"]["repeat_contexts"],
            0,
        )
        self.assertEqual(
            summary["pair_context_winner_unanimous_rate"]["0"],
            1.0,
        )

    def test_aggregate_preserves_game_cluster_coverage(self) -> None:
        row = {
            "successful_runs": 1,
            "failed_runs": 1,
            "matched_pairs": 1,
            "divergence_pairs": 1,
            "within_2_actions": 1,
            "within_8_actions": 1,
            "within_8_actions_rate": 1.0,
            "failure_later_tries_winning_type_pairs": 1,
            "failure_later_tries_winning_type_rate": 1.0,
            "unique_divergence_states": 1,
            "unique_state_winner_unanimous_rate": 1.0,
            "unique_state_failure_action_also_winning_rate": 0.0,
            "context_support": {
                str(length): {
                    "unique_contexts": 1,
                    "repeat_contexts": 1,
                    "winner_action_unanimous_rate": 1.0,
                }
                for length in range(5)
            },
            "pair_context_winner_unanimous_rate": {
                str(length): 1.0 for length in range(5)
            },
            "pair_context_failure_action_also_winning_rate": {
                str(length): 0.0 for length in range(5)
            },
        }
        aggregate = aggregate_game_summaries(
            {
                "a": dict(row),
                "b": {**row, "matched_pairs": 0, "divergence_pairs": 0,
                      "within_2_actions": 0, "within_8_actions": 0,
                      "within_8_actions_rate": 0.0,
                      "failure_later_tries_winning_type_pairs": 0,
                      "failure_later_tries_winning_type_rate": 0.0,
                      "unique_divergence_states": 0},
            }
        )
        self.assertEqual(aggregate["games_replayed"], 2)
        self.assertEqual(aggregate["games_with_success_and_failure"], 1)
        self.assertEqual(aggregate["divergence_pairs"], 1)


if __name__ == "__main__":
    unittest.main()
