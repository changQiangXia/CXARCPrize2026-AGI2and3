from __future__ import annotations

import unittest

import numpy as np

from src.eval_arc3_budget_rollout_qwen import (
    build_rollout_prompt,
    select_pilot_records,
)


class BudgetRolloutPromptTests(unittest.TestCase):
    def test_budget_arms_insert_only_their_own_line(self) -> None:
        values = {
            "board": np.zeros((4, 4), dtype=np.int16),
            "level": 1,
            "recent_actions": ["UP"],
            "valid_actions": ["UP", "DOWN"],
            "remaining": 7,
        }
        base = build_rollout_prompt(arm="base", **values)
        neutral = build_rollout_prompt(arm="neutral", **values)
        fact = build_rollout_prompt(arm="budget_fact", **values)
        urgent = build_rollout_prompt(arm="budget_urgent", **values)
        self.assertNotIn("Visible action meter", base)
        self.assertNotIn("Visible action meter", neutral)
        self.assertIn("approximately 7 actions", fact)
        self.assertIn("only about 7 actions", urgent)

    def test_pilot_selects_high_middle_low_budgets(self) -> None:
        rows = []
        for remaining in (10, 9, 8, 7, 6, 5, 4, 3, 2):
            rows.append(
                {
                    "game": "game",
                    "level": 1,
                    "action_index": 20 - remaining,
                    "budget": {"remaining_actions": remaining},
                }
            )
        selected = select_pilot_records(rows)
        self.assertEqual(
            [row["budget"]["remaining_actions"] for row in selected],
            [10, 6, 2],
        )


if __name__ == "__main__":
    unittest.main()
