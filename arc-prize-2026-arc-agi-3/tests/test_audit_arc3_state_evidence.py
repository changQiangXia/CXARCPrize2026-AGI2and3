"""Regression tests for state-evidence operator replay."""

from __future__ import annotations

import unittest

from src.audit_arc3_state_evidence import (
    DEFAULT_DRAIN_AUDIT,
    DEFAULT_EVENTS,
    DEFAULT_PUBLIC_EVENTS,
    cycle_trigger_audit,
    replay_evidence,
    transition_outcome_audit,
)


class StateEvidenceReplayTests(unittest.TestCase):
    def test_replay_has_bounded_real_checkpoint_evidence(self) -> None:
        report = replay_evidence(DEFAULT_DRAIN_AUDIT, DEFAULT_EVENTS)
        self.assertEqual(report["checkpoints"], 13)
        self.assertLessEqual(report["max_rendered_chars"], 1_200)
        self.assertGreater(report["mean_rendered_chars"], 400)
        self.assertEqual(report["component_move_count"], 19)
        self.assertEqual(report["action_effect_transitions"], 403)
        self.assertEqual(report["control_checkpoints"], 7)
        self.assertEqual(report["mouse_checkpoints"], 9)
        self.assertEqual(report["ranked_probe_checkpoints"], 7)
        self.assertEqual(report["control_probe_matches_next"], 3)
        self.assertEqual(report["control_probe_differs_from_next"], 4)
        self.assertEqual(report["inferred_control_checkpoints"], 2)
        self.assertEqual(report["inferred_control_count"], 3)
        self.assertEqual(report["inferred_future_observations"], 19)
        self.assertEqual(
            report["inferred_hypotheses_with_exact_future_support"],
            2,
        )
        self.assertLessEqual(report["max_combined_evidence_chars"], 1600)
        self.assertGreater(report["mean_action_effect_chars"], 150)
        self.assertEqual(
            report["effect_counts"],
            {
                "border_only": 2,
                "global_change": 3,
                "local_change": 8,
            },
        )
        self.assertEqual(
            report["cycle_counts"],
            {"0": 10, "1": 2, "4": 1},
        )
        public = transition_outcome_audit(DEFAULT_PUBLIC_EVENTS)
        self.assertEqual(public["completed"]["levels"], 17)
        self.assertEqual(public["incomplete"]["levels"], 25)
        self.assertGreater(
            public["incomplete"]["noop_rate"],
            public["completed"]["noop_rate"],
        )
        self.assertEqual(
            public["incomplete"]["levels_with_cycle_tail"],
            9,
        )

    def test_persistent_cycle_audit_separates_completion_outcomes(self) -> None:
        report = cycle_trigger_audit(DEFAULT_PUBLIC_EVENTS)
        self.assertEqual(report["policy"]["confirmations"], 4)
        self.assertEqual(report["completed"]["levels"], 17)
        self.assertEqual(report["completed"]["levels_with_trigger"], 5)
        self.assertEqual(report["completed"]["triggers"], 8)
        self.assertEqual(report["incomplete"]["levels"], 25)
        self.assertEqual(report["incomplete"]["levels_with_trigger"], 13)
        self.assertEqual(report["incomplete"]["triggers"], 24)
        memory = cycle_trigger_audit(DEFAULT_EVENTS)
        self.assertEqual(memory["completed"]["levels_with_trigger"], 2)
        self.assertEqual(memory["completed"]["triggers"], 3)
        self.assertEqual(memory["incomplete"]["levels_with_trigger"], 0)


if __name__ == "__main__":
    unittest.main()
