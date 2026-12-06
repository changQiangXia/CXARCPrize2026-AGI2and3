"""Tests for the deferred H77 + H73 + H74 stack."""

from __future__ import annotations

import unittest

from src.validate_arc3_rule_only_memory_action_loop_candidate import validate


class RuleOnlyMemoryActionLoopCandidateTests(unittest.TestCase):
    def test_candidate_passes_but_remains_deferred(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertFalse(report["ready_for_dev_request"])
        self.assertEqual(report["changed_cell_indices"], [0, 22])
        self.assertTrue(
            report["checks"]["rule_only_memory_preserved"]
        )
        self.assertTrue(
            report["checks"]["step_verification_enabled_once"]
        )
        self.assertTrue(report["checks"]["auto_frame_diff_enabled_once"])


if __name__ == "__main__":
    unittest.main()
