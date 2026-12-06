"""Tests for pass-0 top3-prior adoption accounting."""

from __future__ import annotations

import unittest

from src.audit_arc3_top3_pass0_adoption import simulate_gate


def _record(
    event_index: int,
    *,
    level: int,
    action: str,
    effect: str,
) -> dict:
    return {
        "game": "g",
        "path": "/tmp/g.jsonl",
        "event_index": event_index,
        "level": level,
        "action": action,
        "effect": effect,
    }


class Top3Pass0AdoptionTests(unittest.TestCase):
    def test_gate_and_top3_matching(self) -> None:
        records = [
            _record(1, level=1, action="RIGHT", effect="gameplay_change"),
            _record(2, level=1, action="UP", effect="gameplay_change"),
            _record(3, level=1, action="RIGHT", effect="level_completed"),
            _record(4, level=2, action="UP", effect="gameplay_change"),
        ]
        eligible = simulate_gate(records, gate=3)
        suppressed = simulate_gate(records, gate=4)
        self.assertEqual(eligible["injections"], 1)
        self.assertEqual(eligible["control_first"], 1)
        self.assertEqual(eligible["top1_hits"], 0)
        self.assertEqual(eligible["top3_hits"], 1)
        self.assertEqual(suppressed["injections"], 0)

    def test_mouse_first_action_is_not_control_comparable(self) -> None:
        records = [
            _record(1, level=1, action="RIGHT", effect="level_completed"),
            _record(2, level=2, action="MOUSE(3,4)", effect="gameplay_change"),
        ]
        result = simulate_gate(records, gate=1)
        self.assertEqual(result["injections"], 1)
        self.assertEqual(result["control_first"], 0)
        self.assertEqual(result["top3_hits"], 0)


if __name__ == "__main__":
    unittest.main()
