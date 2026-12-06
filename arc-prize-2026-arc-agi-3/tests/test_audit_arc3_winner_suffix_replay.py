"""Tests for winner-suffix extraction, independent of the game engine."""

from __future__ import annotations

import unittest

from src.audit_arc3_winner_suffix_replay import (
    extract_completed_level_suffixes,
)


def event(
    action: str,
    *,
    level: int,
    completed: bool = False,
    run_complete: bool = False,
) -> dict:
    return {
        "type": "action",
        "action_name": action,
        "level": level,
        "level_completed": completed,
        "run_complete": run_complete,
    }


class WinnerSuffixExtractionTests(unittest.TestCase):
    def test_discards_failed_attempt_before_last_reset(self) -> None:
        actions = [
            event("RIGHT", level=1),
            event("LEFT", level=1),
            event("RESET", level=1),
            event("RIGHT", level=1, completed=True),
        ]
        segments = extract_completed_level_suffixes(actions)
        self.assertEqual(len(segments), 1)
        self.assertEqual(len(segments[0].actions), 1)
        self.assertEqual(segments[0].actions[0]["action_name"], "RIGHT")
        self.assertEqual(
            segments[0].discarded_prefix_actions,
            3,
        )

    def test_keeps_each_completed_level_segment(self) -> None:
        actions = [
            event("RIGHT", level=1, completed=True),
            event("UP", level=2),
            event("DOWN", level=2, completed=True),
            event("LEFT", level=3),
        ]
        segments = extract_completed_level_suffixes(actions)
        self.assertEqual(
            [[item["action_name"] for item in segment.actions] for segment in segments],
            [["RIGHT"], ["UP", "DOWN"]],
        )

    def test_includes_final_segment_of_full_win(self) -> None:
        actions = [
            event("RIGHT", level=1, completed=True),
            event("UP", level=2),
            event("DOWN", level=2, run_complete=True),
        ]
        segments = extract_completed_level_suffixes(actions)
        self.assertEqual(len(segments), 2)
        self.assertEqual(
            [item["action_name"] for item in segments[-1].actions],
            ["UP", "DOWN"],
        )


if __name__ == "__main__":
    unittest.main()
