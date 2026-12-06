"""Unit tests for the adaptive goal-reset exact-game proxy."""

from __future__ import annotations

import unittest

from src.eval_arc3_adaptive_goal_reset_proxy import (
    _escape_action,
    render_reset_prompt,
    select_checkpoints,
)


class AdaptiveGoalResetProxyTests(unittest.TestCase):
    def test_reset_prompt_contains_action_pattern(self) -> None:
        prompt = render_reset_prompt(
            "base prompt",
            actions=["RIGHT"] * 32,
        )
        self.assertIn("DECISION RESET", prompt)
        self.assertIn("early_stagnation=true", prompt)
        self.assertIn("Return only the JSON action object", prompt)

    def test_escape_action_prefers_unused_distinct_control(self) -> None:
        self.assertEqual(
            _escape_action(
                ["UP", "DOWN", "LEFT", "RIGHT"],
                last_action="RIGHT",
                recent_actions=["RIGHT"] * 20 + ["UP", "LEFT"],
            ),
            "DOWN",
        )

    def test_checkpoint_selection_prefers_incomplete_early_stagnation(self) -> None:
        repeated = [{"action": {"id": "ACTION4"}}] * 130
        payload = {
            "game_runs": [
                {
                    "game_id": "tr87-00000000",
                    "levels_completed": 0,
                    "actions_per_level": [130],
                    "history": repeated,
                },
                {
                    "game_id": "ar25-11111111",
                    "levels_completed": 0,
                    "actions_per_level": [130],
                    "history": repeated,
                },
            ]
        }
        checkpoints = select_checkpoints(payload, max_per_game=1)
        self.assertEqual(len(checkpoints), 1)
        self.assertEqual(checkpoints[0]["game_id"], "tr87-00000000")
        self.assertEqual(checkpoints[0]["action_num"], 60)


if __name__ == "__main__":
    unittest.main()
