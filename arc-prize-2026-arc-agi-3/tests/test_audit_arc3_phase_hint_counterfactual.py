"""Tests for phase-failure hint counterfactual auditing."""

from __future__ import annotations

import unittest

from src.audit_arc3_phase_hint_counterfactual import (
    generic_recovery_candidates,
    select_blocked_records,
    summarize_rows,
)


def record(event_index: int, effect: str) -> dict:
    return {
        "game": "g",
        "path": "events/g.jsonl",
        "event_index": event_index,
        "level": 1,
        "level_after": 1,
        "level_step": event_index + 1,
        "action_num": event_index + 1,
        "action": "UP",
        "state": "s",
        "history": (),
        "effect": effect,
    }


class PhaseHintCounterfactualTests(unittest.TestCase):
    def test_generic_candidates_cover_direction_and_modality_switches(self) -> None:
        candidates = generic_recovery_candidates(
            "UP",
            ["UP", "DOWN", "LEFT", "INTERACT", "MOUSE"],
        )
        self.assertEqual(candidates["inverse_direction"], "DOWN")
        self.assertEqual(candidates["other_direction_first"], "DOWN")
        self.assertEqual(candidates["interact_switch"], "INTERACT")
        self.assertEqual(candidates["nonmouse_change_first"], "DOWN")

    def test_selects_the_first_repeated_blocked_occurrence(self) -> None:
        selected = select_blocked_records(
            [
                record(0, "noop"),
                record(1, "gameplay_change"),
                record(2, "noop"),
                record(3, "noop"),
            ]
        )
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["event_index"], 2)

    def test_summary_separates_observed_and_fallback_hints(self) -> None:
        rows = [
            {
                "game": "a",
                "hint_source": "observed",
                "top1_success": True,
                "any_hint_success": True,
                "top1_level_completed": False,
                "random_effect_rate": 0.25,
                "effects": {"UP": "gameplay_change"},
            },
            {
                "game": "b",
                "hint_source": "low_recent_legal",
                "top1_success": False,
                "any_hint_success": True,
                "top1_level_completed": False,
                "random_effect_rate": 0.50,
                "effects": {"LEFT": "noop"},
            },
        ]
        summary = summarize_rows(rows)
        self.assertEqual(summary["checkpoints"], 2)
        self.assertEqual(summary["observed_hint_checkpoints"], 1)
        self.assertEqual(summary["fallback_hint_checkpoints"], 1)
        self.assertAlmostEqual(summary["top1_effect_rate"], 0.5)
        self.assertAlmostEqual(summary["any_hint_effect_rate"], 1.0)
        self.assertAlmostEqual(summary["top1_minus_random"], 0.125)


if __name__ == "__main__":
    unittest.main()
