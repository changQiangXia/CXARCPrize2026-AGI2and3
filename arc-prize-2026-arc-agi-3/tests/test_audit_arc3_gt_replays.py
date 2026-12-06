"""Tests for human GT replay RESET segmentation."""

from __future__ import annotations

import unittest

import numpy as np

from src.audit_arc3_gt_replays import (
    human_transition_records,
    normalize_action_id,
    noop_response_summary,
    segment_attempts,
)
from src.audit_arc3_gt_phase_guard import (
    paired_rate_delta,
    phase4_model_conflicts,
    summarize_action_families,
)


def row(action_id, *, state="NOT_FINISHED", levels=0):
    return {
        "data": {
            "action_input": {"id": action_id},
            "state": state,
            "levels_completed": levels,
        }
    }


class GTReplayAuditTests(unittest.TestCase):
    def test_action_names_are_normalized(self) -> None:
        self.assertEqual(normalize_action_id("RESET"), 0)
        self.assertEqual(normalize_action_id("ACTION4"), 4)
        self.assertEqual(normalize_action_id("6"), 6)
        self.assertIsNone(normalize_action_id(None))

    def test_game_over_then_reset_starts_a_new_attempt(self) -> None:
        attempts = segment_attempts(
            [
                row(0),
                row(4),
                row(4, state="GAME_OVER"),
                row(0),
                row(3),
                row(3, state="WIN", levels=1),
            ]
        )
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[0]["actions"], 2)
        self.assertEqual(attempts[0]["reset_trigger"], "game_over")
        self.assertEqual(attempts[1]["first_level_actions"], 2)
        self.assertTrue(attempts[1]["won"])

    def test_manual_reset_is_distinguished(self) -> None:
        attempts = segment_attempts(
            [
                row(0),
                row(2),
                row(0),
                row(3, state="WIN"),
            ]
        )
        self.assertEqual(attempts[0]["reset_trigger"], "manual")
        self.assertEqual(attempts[0]["max_levels"], 0)

    def test_string_reset_is_recognized(self) -> None:
        attempts = segment_attempts(
            [
                row("RESET"),
                row("ACTION2"),
                row(3, state="WIN", levels=1),
            ]
        )
        self.assertEqual(len(attempts), 1)
        self.assertTrue(attempts[0]["won"])

    def test_noop_response_distinguishes_exact_change(self) -> None:
        frame0 = np.zeros((4, 4), dtype=np.int16).tolist()
        frame1 = frame0
        frame2 = np.zeros((4, 4), dtype=np.int16)
        frame2[1, 1] = 1

        def event(action_id, frame):
            return {
                "data": {
                    "action_input": {
                        "id": action_id,
                        "data": {},
                    },
                    "frame": [frame],
                }
            }

        summary = noop_response_summary(
            [
                event("RESET", frame0),
                event("ACTION1", frame1),
                event("ACTION2", frame2.tolist()),
            ]
        )
        self.assertEqual(summary["opportunities"], 1)
        self.assertEqual(summary["same_exact"], 0)
        self.assertEqual(summary["changed_exact_next_effective"], 1)

    def test_human_transition_records_canonicalize_mouse(self) -> None:
        frame0 = np.zeros((8, 8), dtype=np.int16)
        frame1 = frame0.copy()
        frame1[3, 4] = 1

        def event(action_id, frame, *, levels=0, data=None):
            return {
                "data": {
                    "action_input": {
                        "id": action_id,
                        "data": data or {},
                    },
                    "frame": [frame.tolist()],
                    "levels_completed": levels,
                    "state": "NOT_FINISHED",
                }
            }

        records = human_transition_records(
            [
                event("RESET", frame0),
                event(
                    "ACTION6",
                    frame1,
                    data={"x": 4, "y": 3},
                ),
            ],
            game="g",
        )
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["action"], "MOUSE(3,4)")
        self.assertEqual(records[0]["effect"], "gameplay_change")
        self.assertEqual(records[0]["history"], ())
        self.assertEqual(records[0]["scope"], "g#1")

    def test_human_transition_history_stops_at_reset(self) -> None:
        frame = np.zeros((8, 8), dtype=np.int16)

        def event(action_id):
            return {
                "data": {
                    "action_input": {"id": action_id, "data": {}},
                    "frame": [frame.tolist()],
                    "levels_completed": 0,
                    "state": "NOT_FINISHED",
                }
            }

        records = human_transition_records(
            [
                event("RESET"),
                event("ACTION1"),
                event("ACTION2"),
                event("RESET"),
                event("ACTION1"),
            ],
            game="g",
        )
        self.assertEqual(len(records), 3)
        self.assertEqual(records[1]["history"], (("UP", "noop"),))
        self.assertEqual(records[2]["history"], ())
        self.assertNotEqual(records[0]["scope"], records[2]["scope"])

    def test_phase_guard_family_summary_respects_reset_scope(self) -> None:
        base = {
            "game": "g",
            "level": 1,
            "state": "s",
            "action": "MOUSE(3,4)",
            "history": (),
        }
        summary = summarize_action_families(
            [
                {**base, "scope": "g#1", "effect": "noop"},
                {**base, "scope": "g#1", "effect": "noop"},
                {**base, "scope": "g#2", "effect": "gameplay_change"},
            ],
            context_window=3,
        )
        self.assertEqual(
            summary["MOUSE"],
            {
                "failure_groups": 1,
                "potential_redundant_actions": 1,
                "groups_with_later_success": 0,
            },
        )

    def test_phase4_conflict_reports_action_timing(self) -> None:
        base = {
            "game": "g",
            "level": 1,
            "state": "s",
            "action": "UP",
            "history": (),
        }
        conflicts = phase4_model_conflicts(
            [
                {
                    **base,
                    "event_index": 10,
                    "action_num": 5,
                    "level_step": 1,
                    "effect": "noop",
                },
                {
                    **base,
                    "event_index": 14,
                    "action_num": 9,
                    "level_step": 5,
                    "effect": "gameplay_change",
                },
            ]
        )
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["game"], "g")
        self.assertEqual(
            [event["effect"] for event in conflicts[0]["events"]],
            ["noop", "gameplay_change"],
        )

    def test_paired_rate_delta_reports_game_level_direction(self) -> None:
        delta = paired_rate_delta(
            {"a": 100, "b": 100, "c": 100},
            {"a": 10, "b": 20, "c": 20},
            {"a": 20, "b": 20, "c": 10},
        )
        self.assertEqual(delta["absolute_delta"], 0)
        self.assertEqual(delta["wins"], 1)
        self.assertEqual(delta["ties"], 1)
        self.assertEqual(delta["losses"], 1)
        self.assertLessEqual(
            delta["rate_delta_lower"],
            delta["mean_rate_delta"],
        )
        self.assertLessEqual(
            delta["mean_rate_delta"],
            delta["rate_delta_upper"],
        )


if __name__ == "__main__":
    unittest.main()
