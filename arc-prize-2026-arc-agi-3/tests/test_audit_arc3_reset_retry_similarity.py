from __future__ import annotations

import unittest

from src.audit_arc3_reset_retry_similarity import (
    attempt_pair,
    prefix_length,
    segment_attempts,
)


class RetrySimilarityTests(unittest.TestCase):
    def test_segments_reset_and_game_over_attempts(self) -> None:
        events = [
            {"type": "initial", "level": 1, "action_num": 0},
            {"type": "action", "action_display": "UP", "level": 1, "action_num": 1},
            {"type": "action", "action_display": "DOWN", "level": 1, "game_over": True, "action_num": 2},
            {"type": "action", "action_display": "RESET", "level": 1, "action_num": 3},
            {"type": "action", "action_display": "LEFT", "level": 1, "level_completed": True, "action_num": 4},
        ]
        attempts = segment_attempts(events)
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[0]["actions"], ["UP", "DOWN"])
        self.assertEqual(attempts[0]["end_reason"], "game_over")
        self.assertTrue(attempts[1]["success"])

    def test_prefix_and_pair_similarity(self) -> None:
        self.assertEqual(prefix_length(["UP", "UP", "LEFT"], ["UP", "UP", "RIGHT"]), 2)
        pair = attempt_pair(
            {"actions": ["UP", "UP", "LEFT"], "end_reason": "reset"},
            {"actions": ["UP", "UP", "RIGHT"], "success": True, "end_reason": "level_completed"},
        )
        self.assertTrue(pair["first_action_same"])
        self.assertEqual(pair["common_prefix"], 2)
        self.assertGreater(pair["sequence_similarity"], 0.5)


if __name__ == "__main__":
    unittest.main()
