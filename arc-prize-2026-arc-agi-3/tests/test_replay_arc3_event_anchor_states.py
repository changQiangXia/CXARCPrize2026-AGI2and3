"""Tests for event-state board extraction."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from src.replay_arc3_event_anchor_states import _event_state_boards


class EventStateBoardTests(unittest.TestCase):
    def test_action_boards_are_shifted_to_pre_action_states(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "events.jsonl"
            rows = [
                {"type": "initial", "board": [[0]]},
                {"type": "action", "board": [[1]]},
                {"type": "action", "board": [[2]]},
            ]
            path.write_text(
                "".join(json.dumps(row) + "\n" for row in rows),
                encoding="utf-8",
            )
            boards = _event_state_boards(path)
        self.assertEqual([board.tolist() for board in boards], [[[0]], [[1]]])
        self.assertTrue(all(board.dtype == np.int16 for board in boards))


if __name__ == "__main__":
    unittest.main()
