"""Tests for generated evidence-loop candidate validation."""

from __future__ import annotations

import unittest

from src.validate_arc3_evidence_loop_candidate import validate


class EvidenceLoopCandidateValidatorTests(unittest.TestCase):
    def test_generated_pair_is_locally_ready(self) -> None:
        report = validate()
        self.assertTrue(report["ok"], report)
        self.assertTrue(report["ready_for_local_replay"])
        self.assertTrue(report["remote_dev_preflight_ready"])
        self.assertFalse(report["ready_for_remote_dev"])
        self.assertIn("explicit user approval", report["remote_dev_blocker"])
        self.assertTrue(all(report["freeze_checks"].values()))
        self.assertIn(
            "no kernel push or dev run is authorized",
            report["remote_dev_status"],
        )
        self.assertEqual(
            report["treatment"]["differing_cell_indices"],
            [0, 30],
        )


if __name__ == "__main__":
    unittest.main()
