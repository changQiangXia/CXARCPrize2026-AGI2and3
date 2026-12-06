"""Tests for counterfactual exact-state no-op guard replay."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_noop_guard_replay import audit_events


def _board(*, border: int = 0) -> list[list[int]]:
    board = [[0] * 10 for _ in range(10)]
    board[0][0] = border
    board[5][5] = 3
    return board


class NoopGuardReplayTests(unittest.TestCase):
    def test_counts_exact_repeats_with_override_allowance(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "game_events.jsonl"
            events = [
                {
                    "board": _board(),
                    "level": 2,
                    "action_num": 1,
                    "action_display": None,
                },
                {
                    "board": _board(),
                    "level": 2,
                    "action_num": 2,
                    "action_display": "UP",
                },
                {
                    "board": _board(),
                    "level": 2,
                    "action_num": 3,
                    "action_display": "UP",
                },
                {
                    "board": _board(),
                    "level": 2,
                    "action_num": 4,
                    "action_display": "UP",
                },
            ]
            path.write_text(
                "\n".join(json.dumps(event) for event in events) + "\n"
            )
            report = audit_events(path)
            self.assertEqual(report["actual_noop_actions"], 3)
            self.assertEqual(report["repeated_noop_events"], 2)
            self.assertEqual(report["potential_blocked_actions"], 1)
            self.assertEqual(report["maximum_override_actions"], 1)
            self.assertEqual(report["later_success_conflicts"], 0)

    def test_border_only_change_breaks_whole_frame_identity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "game_events.jsonl"
            events = [
                {
                    "board": _board(border=0),
                    "level": 2,
                    "action_num": 1,
                    "action_display": None,
                },
                {
                    "board": _board(border=0),
                    "level": 2,
                    "action_num": 2,
                    "action_display": "LEFT",
                },
                {
                    "board": _board(border=1),
                    "level": 2,
                    "action_num": 2,
                    "action_display": None,
                },
                {
                    "board": _board(border=1),
                    "level": 2,
                    "action_num": 3,
                    "action_display": "LEFT",
                },
            ]
            path.write_text(
                "\n".join(json.dumps(event) for event in events) + "\n"
            )
            report = audit_events(path)
            self.assertEqual(report["actual_noop_actions"], 2)
            self.assertEqual(report["repeated_noop_events"], 0)
            self.assertEqual(report["potential_blocked_actions"], 0)

    def test_level_one_is_not_guarded(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "game_events.jsonl"
            events = [
                {
                    "board": _board(),
                    "level": 1,
                    "action_num": 1,
                    "action_display": None,
                },
                {
                    "board": _board(),
                    "level": 1,
                    "action_num": 2,
                    "action_display": "UP",
                },
                {
                    "board": _board(),
                    "level": 1,
                    "action_num": 3,
                    "action_display": "UP",
                },
            ]
            path.write_text(
                "\n".join(json.dumps(event) for event in events) + "\n"
            )
            report = audit_events(path)
            self.assertEqual(report["actual_noop_actions"], 2)
            self.assertEqual(report["repeated_noop_events"], 0)

    def test_state_border_can_merge_hud_independent_states(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "game_events.jsonl"
            events = [
                {
                    "board": _board(border=0),
                    "level": 2,
                    "action_num": 1,
                    "action_display": None,
                },
                {
                    "board": _board(border=0),
                    "level": 2,
                    "action_num": 2,
                    "action_display": "LEFT",
                },
                {
                    "board": _board(border=1),
                    "level": 2,
                    "action_num": 2,
                    "action_display": None,
                },
                {
                    "board": _board(border=1),
                    "level": 2,
                    "action_num": 3,
                    "action_display": "LEFT",
                },
            ]
            path.write_text(
                "\n".join(json.dumps(event) for event in events) + "\n"
            )
            report = audit_events(path, state_border=4)
            self.assertEqual(report["repeated_noop_events"], 1)
            self.assertEqual(report["potential_blocked_actions"], 1)


if __name__ == "__main__":
    unittest.main()
