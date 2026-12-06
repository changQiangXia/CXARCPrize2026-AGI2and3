"""Regression tests for the ARC-AGI-3 offline post-processing audit."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from src.audit_arc3_postprocess import (
    DEFAULT_BENCHMARK,
    DEFAULT_EVENTS,
    DEFAULT_PUBLIC,
    load_v3_trace,
    public_threshold_audit,
)


class Arc3PostprocessAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        payload = json.loads(Path(DEFAULT_PUBLIC).read_text())
        cls.public = public_threshold_audit(payload["records"])
        cls.v3 = load_v3_trace(DEFAULT_EVENTS, DEFAULT_BENCHMARK)

    def test_public_tail_shape(self) -> None:
        self.assertEqual(self.public["records"], 100)
        self.assertEqual(self.public["games"], 25)
        self.assertEqual(self.public["segments"]["completed"], 417)
        self.assertEqual(self.public["segments"]["incomplete_tail"], 67)
        self.assertAlmostEqual(
            self.public["action_auc_tail_vs_completed"],
            0.820,
            places=3,
        )
        self.assertLess(
            self.public["ratio_auc_tail_vs_completed"],
            0.6,
        )

    def test_original_hard_threshold_never_fires_on_tails(self) -> None:
        row = self.public["absolute_action_thresholds"]["240"]
        self.assertEqual(row["triggered_tails"], 0)

    def test_revised_threshold_has_recoverable_tails(self) -> None:
        row = self.public["absolute_action_thresholds"]["120"]
        self.assertEqual(row["triggered_tails"], 14)
        self.assertEqual(row["recoverable_tails"], 8)
        self.assertEqual(row["completed_level_alarms"], 9)

    def test_v3_has_no_current_policy_false_triggers(self) -> None:
        self.assertEqual(self.v3["action_events"], 52)
        self.assertEqual(self.v3["unchanged_real_actions"], 2)
        self.assertEqual(self.v3["current_policy_triggers"], [])


if __name__ == "__main__":
    unittest.main()
