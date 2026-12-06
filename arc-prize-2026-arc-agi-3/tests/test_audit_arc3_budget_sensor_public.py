from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_budget_sensor_public import (
    first_low_budget_trigger,
    split_attempts,
)


def _board(count: int) -> list[list[int]]:
    board = [[0] * 16 for _ in range(16)]
    board[14][1 : 1 + count] = [7] * count
    if count < 14:
        board[14][1 + count : 15] = [2] * (14 - count)
    return board


def _event(count: int, *, action: str | None = None, game_over: bool = False) -> dict:
    event = {
        "type": "initial" if action is None else "action",
        "board": _board(count),
        "level": 1,
        "action_display": "RESET" if action is None else action,
        "game_over": game_over,
        "level_completed": False,
        "run_complete": False,
    }
    return event


class PublicBudgetSensorAuditTests(unittest.TestCase):
    def test_attempt_splits_on_terminal_event(self) -> None:
        events = [
            _event(9),
            _event(8, action="UP"),
            _event(7, action="UP"),
            _event(6, action="UP", game_over=True),
            _event(9),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "abcd-12345678_p0_events.jsonl"
            path.write_text(
                "\n".join(json.dumps(event) for event in events) + "\n",
                encoding="utf-8",
            )
            attempts = split_attempts(path, events)
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[0]["end_reason"], "game_over")
        self.assertEqual(len(attempts[0]["frames"]), 4)
        self.assertEqual(len(attempts[1]["frames"]), 1)

    def test_low_budget_trigger_uses_prefix_only(self) -> None:
        frames = [_board(count) for count in (14, 13, 12, 11, 10, 9, 8, 7, 6)]
        import numpy as np

        attempt = {
            "path": "sample",
            "game": "abcd",
            "level": 1,
            "frames": [np.asarray(frame, dtype=np.int16) for frame in frames],
            "actions": ["UP"] * 8,
            "levels": [1] * 9,
            "end_reason": "file_end",
        }
        trigger = first_low_budget_trigger(attempt)
        self.assertIsNotNone(trigger)
        assert trigger is not None
        self.assertLessEqual(trigger["remaining_actions"], 10)
        self.assertGreaterEqual(trigger["confidence"], 0.75)
        self.assertEqual(trigger["trigger_action"], 7)
        self.assertEqual(trigger["actions_after_trigger"], 1)


if __name__ == "__main__":
    unittest.main()
