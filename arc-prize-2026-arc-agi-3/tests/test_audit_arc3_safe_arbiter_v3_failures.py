"""Tests for the safe-arbiter terminal failure audit."""

from __future__ import annotations

import unittest

from src.audit_arc3_safe_arbiter_v3_failures import (
    _level_rows,
    classify_terminal,
)


class SafeArbiterFailureAuditTests(unittest.TestCase):
    def test_terminal_classification_separates_timeout_from_normal_turn(self) -> None:
        self.assertEqual(
            classify_terminal(
                "[ANALYZER STATUS]\nrequest_timeout (yielding)"
            ),
            "request_timeout",
        )
        self.assertEqual(
            classify_terminal(
                "[ANALYZER STATUS]\nstep_executed: True"
            ),
            "normal_turn_at_budget_end",
        )
        self.assertEqual(
            classify_terminal(
                "[ANALYZER STATUS]\nstep_executed: False"
            ),
            "no_action_at_budget_end",
        )

    def test_level_rows_preserve_exact_action_counts(self) -> None:
        actions = [
            {
                "action_display": "RIGHT",
                "board_ascii": str(index),
                "board_changed": True,
            }
            for index in range(5)
        ]
        rows = _level_rows(actions, [2, 3])
        self.assertEqual([row["actions"] for row in rows], [2, 3])
        self.assertEqual(rows[1]["action_counts"], {"RIGHT": 3})


if __name__ == "__main__":
    unittest.main()
