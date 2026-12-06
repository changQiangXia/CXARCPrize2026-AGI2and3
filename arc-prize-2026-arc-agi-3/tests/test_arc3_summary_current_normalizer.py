"""Tests for deterministic CURRENT metadata repair."""

from __future__ import annotations

import unittest

from src.arc3_summary_current_normalizer import (
    current_header,
    normalize_current_line,
    summary_status,
)


class SummaryCurrentNormalizerTests(unittest.TestCase):
    def test_status_priority(self) -> None:
        self.assertEqual(
            summary_status(
                {
                    "run_complete": True,
                    "level_transition": True,
                    "game_over": True,
                }
            ),
            "GAME_WON",
        )
        self.assertEqual(
            summary_status(
                {"level_transition": True, "executed_count": 1}
            ),
            "LEVEL_ADVANCED",
        )
        self.assertEqual(
            summary_status(
                {
                    "executed_count": 1,
                    "gameplay_changed": False,
                }
            ),
            "SAME_LEVEL",
        )
        self.assertEqual(
            summary_status({"executed_count": 1, "gameplay_changed": True}),
            "SAME_LEVEL",
        )
        self.assertIsNone(summary_status({"stale": True}))

    def test_header_uses_runtime_level_and_end_action(self) -> None:
        self.assertEqual(
            current_header(
                {
                    "level": 4,
                    "end_action_num": 82,
                    "executed_count": 1,
                    "gameplay_changed": True,
                    "executed_actions": ["LEFT", "SPACE"],
                }
            ),
            (
                "CURRENT: level 4, step 82, "
                "status=SAME_LEVEL, last=SPACE."
            ),
        )

    def test_existing_current_is_repaired_without_dropping_evidence(self) -> None:
        text = (
            "CURRENT: Level 8, progress completed; box is red and gate is open.\n"
            "VERIFIED: gate opened after key."
        )
        repaired = normalize_current_line(
            text,
            {
                "level": 8,
                "end_action_num": 142,
                "executed_count": 1,
                "gameplay_changed": True,
            },
        )
        self.assertIn("step 142", repaired)
        self.assertIn("status=SAME_LEVEL", repaired)
        self.assertNotIn("progress completed", repaired.lower())
        self.assertIn("box is red and gate is open", repaired)
        self.assertIn("VERIFIED:", repaired)

    def test_absent_current_gets_deterministic_header(self) -> None:
        repaired = normalize_current_line(
            "VERIFIED: none.",
            {
                "level": 2,
                "end_action_num": 10,
                "executed_count": 1,
                "gameplay_changed": False,
            },
        )
        self.assertTrue(
            repaired.startswith(
                "CURRENT: level 2, step 10, status=SAME_LEVEL"
            )
        )

    def test_malformed_runtime_values_fail_closed(self) -> None:
        text = "CURRENT: keep this text."
        self.assertEqual(
            normalize_current_line(
                text,
                {
                    "level": "not-a-level",
                    "end_action_num": 10,
                    "executed_count": 1,
                },
            ),
            text,
        )
        self.assertEqual(
            normalize_current_line(
                text,
                {
                    "level": 2,
                    "end_action_num": None,
                    "executed_count": 1,
                },
            ),
            text,
        )

    def test_successful_progress_wording_is_repaired(self) -> None:
        repaired = normalize_current_line(
            "CURRENT: Level 7, step 202, progress successful; safe landing.",
            {
                "level": 7,
                "end_action_num": 202,
                "executed_count": 1,
            },
        )
        self.assertIn("status=SAME_LEVEL", repaired)
        self.assertNotIn("progress successful", repaired.lower())
        self.assertIn("safe landing", repaired)


if __name__ == "__main__":
    unittest.main()
