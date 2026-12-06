"""Tests for the ARC3 operator counterfactual report helpers."""

from __future__ import annotations

import unittest

from src.audit_arc3_operator_counterfactual import (
    _checkpoint_indices,
    _summarize_records,
    render_markdown,
)


class OperatorCounterfactualTests(unittest.TestCase):
    def test_checkpoint_indices_are_bounded(self) -> None:
        self.assertEqual(_checkpoint_indices(20), [8, 16])
        self.assertEqual(_checkpoint_indices(70), [8, 16, 24, 32, 48, 64])

    def test_summary_distinguishes_effective_and_noop_probes(self) -> None:
        records = [
            {
                "checkpoint_key": "a:8",
                "game": "a",
                "checkpoint": 8,
                "probe_action": "UP",
                "probe_kind": "control",
                "probe_rank": 1,
                "probe_effect": "local_change",
                "probe_error": None,
                "inferred": False,
                "actual_next_action": "LEFT",
                "actual_next_effect": "local_change",
                "probe_matches_actual_next": False,
                "probe_matches_next_state": False,
                "probe_matches_future_state": True,
                "probe_advances_canonical": True,
            },
            {
                "checkpoint_key": "a:8",
                "game": "a",
                "checkpoint": 8,
                "probe_action": "MOUSE(1,1)",
                "probe_kind": "coordinate",
                "probe_rank": 2,
                "probe_effect": "noop",
                "probe_error": None,
                "inferred": False,
                "actual_next_action": "LEFT",
                "actual_next_effect": "local_change",
                "probe_matches_actual_next": False,
                "probe_matches_next_state": False,
                "probe_matches_future_state": False,
                "probe_advances_canonical": False,
            },
            {
                "checkpoint_key": "b:16",
                "game": "b",
                "checkpoint": 16,
                "probe_action": "RIGHT",
                "probe_kind": "coordinate",
                "probe_rank": 1,
                "probe_effect": "global_change",
                "probe_error": None,
                "inferred": True,
                "actual_next_action": "DOWN",
                "actual_next_effect": "noop",
                "probe_matches_actual_next": False,
                "probe_matches_next_state": True,
                "probe_matches_future_state": True,
                "probe_advances_canonical": True,
            },
        ]
        summary = _summarize_records(records)
        self.assertEqual(summary["checkpoints_examined"], 2)
        self.assertEqual(summary["probes_tested"], 3)
        self.assertEqual(summary["probe_effective"], 2)
        self.assertAlmostEqual(summary["probe_effective_rate"], 2 / 3)
        self.assertEqual(summary["inferred_probes_tested"], 1)
        self.assertEqual(summary["actual_next_nonnoop"], 2)
        self.assertEqual(summary["probe_matches_next_state"], 1)
        self.assertEqual(summary["probe_matches_future_state"], 2)
        self.assertEqual(summary["probe_advances_canonical"], 2)
        self.assertEqual(
            summary["probe_rank_effectiveness"]["control"]["1"][
                "effective"
            ],
            1,
        )
        report = {
            "created_at": "2026-10-24T00:00:00Z",
            "panel": "fixture",
            "summary": summary,
            "records": records,
            "claim_boundary": "fixture only",
        }
        self.assertIn(
            "ARC3 Operator Counterfactual Audit",
            render_markdown(report),
        )


if __name__ == "__main__":
    unittest.main()
