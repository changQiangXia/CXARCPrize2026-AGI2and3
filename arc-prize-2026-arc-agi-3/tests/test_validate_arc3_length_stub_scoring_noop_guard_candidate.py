"""Tests for H80 exact no-op repeat guard."""

from __future__ import annotations

import unittest

from src.validate_arc3_length_stub_scoring_noop_guard_candidate import validate


class NoopGuardCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(report["changed_cell_indices"], [0, 22])
        self.assertTrue(report["guard_behavior"]["known_noop_blocked"])
        self.assertTrue(
            report["guard_behavior"]["immediate_reissue_overrides"]
        )
        self.assertTrue(
            report["guard_behavior"]["gameplay_change_removes_verdict"]
        )
        self.assertTrue(
            report["guard_behavior"]["level_change_clears_store"]
        )


if __name__ == "__main__":
    unittest.main()
