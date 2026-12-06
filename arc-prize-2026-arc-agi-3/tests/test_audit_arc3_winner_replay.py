"""Tests for winner-path replay event parsing and segmentation."""

from __future__ import annotations

import unittest

from src.audit_arc3_winner_replay import (
    _event_action,
    _successful_segments,
)


class WinnerReplayAuditTests(unittest.TestCase):
    def test_mouse_action_uses_model_row_col_order(self) -> None:
        name, data = _event_action(
            {
                "action_name": "ACTION6",
                "action_display": "MOUSE(row=12, col=34)",
            }
        )
        self.assertEqual(name, "ACTION6")
        self.assertEqual(data, {"y": 12, "x": 34})

    def test_successful_level_segments_split_at_completion(self) -> None:
        actions = [
            {
                "action_name": "ACTION1",
                "action_num": 1,
                "level": 1,
                "board": [[0]],
            },
            {
                "action_name": "ACTION5",
                "action_num": 2,
                "level": 1,
                "level_completed": True,
                "board": [[1]],
            },
            {
                "action_name": "ACTION2",
                "action_num": 3,
                "level": 2,
                "board": [[1]],
            },
            {
                "action_name": "ACTION5",
                "action_num": 4,
                "level": 2,
                "level_completed": True,
                "board": [[2]],
            },
        ]
        segments = _successful_segments(actions)
        self.assertEqual(len(segments), 2)
        self.assertEqual(segments[0]["actions"], 2)
        self.assertEqual(segments[1]["actions"], 2)
        self.assertEqual(segments[1]["level_before"], 2)
        self.assertEqual(segments[1]["level_after"], 3)


if __name__ == "__main__":
    unittest.main()
