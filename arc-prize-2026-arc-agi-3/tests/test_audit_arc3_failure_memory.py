"""Tests for phase-aware repeated-failure memory auditing."""

from __future__ import annotations

import unittest

from src.audit_arc3_failure_memory import (
    interior_state_key,
    summarize_failure_witness,
    summarize_policy,
)


def record(
    *,
    effect: str,
    history: tuple[tuple[str, str], ...] = (),
    action: str = "RIGHT",
    level_step: int = 1,
) -> dict:
    return {
        "game": "g",
        "level": 1,
        "state": "s",
        "action": action,
        "effect": effect,
        "history": history,
        "level_step": level_step,
    }


class FailureMemoryAuditTests(unittest.TestCase):
    def test_interior_hash_ignores_outer_two_cell_hud(self) -> None:
        left = [[0] * 8 for _ in range(8)]
        right = [row[:] for row in left]
        right[0][0] = 9
        right[1][7] = 8
        right[6][0] = 7
        right[7][7] = 6
        self.assertEqual(
            interior_state_key(left),
            interior_state_key(right),
        )
        right[3][3] = 5
        self.assertNotEqual(
            interior_state_key(left),
            interior_state_key(right),
        )

    def test_history_context_separates_a_later_success(self) -> None:
        records = [
            record(effect="noop", history=(("UP", "gameplay_change"),)),
            record(
                effect="gameplay_change",
                history=(("LEFT", "hud_only"),),
            ),
        ]
        no_phase = summarize_policy(records)
        contextual = summarize_policy(records, context_window=1)
        self.assertEqual(no_phase["groups_with_later_success"], 1)
        self.assertEqual(contextual["groups_with_later_success"], 0)
        self.assertEqual(
            contextual["repeated_failure_groups"],
            0,
        )

    def test_repeated_failures_report_potential_savings(self) -> None:
        history = (("UP", "gameplay_change"),)
        summary = summarize_policy(
            [
                record(effect="noop", history=history),
                record(effect="noop", history=history),
                record(effect="noop", history=history),
            ],
            context_window=1,
        )
        self.assertEqual(summary["repeated_failure_groups"], 1)
        self.assertEqual(summary["potential_redundant_actions"], 2)
        self.assertEqual(summary["groups_with_later_success"], 0)

    def test_failure_witness_distinguishes_success_and_reset(self) -> None:
        history = (("UP", "gameplay_change"),)
        records = [
            record(effect="noop", history=history, action="LEFT"),
            record(effect="noop", history=history, action="LEFT"),
            record(
                effect="gameplay_change",
                history=history,
                action="RIGHT",
            ),
            record(
                effect="noop",
                history=(("DOWN", "noop"),),
                action="UP",
            ),
            record(
                effect="noop",
                history=(("DOWN", "noop"),),
                action="UP",
            ),
            record(
                effect="gameplay_change",
                history=(("DOWN", "noop"),),
                action="RESET",
            ),
        ]
        report = summarize_failure_witness(records, context_window=1)
        self.assertEqual(report["repeated_failure_keys"], 2)
        self.assertEqual(report["nonreset_success_witness"], 1)
        self.assertEqual(report["reset_only_witness"], 1)
        self.assertEqual(report["no_alternative_observed"], 0)


if __name__ == "__main__":
    unittest.main()
