"""Validation checks for the H64 deterministic CURRENT candidate."""

from __future__ import annotations

import unittest

from src.validate_arc3_adaptive_floor_handoff_current_candidate import (
    validate,
)


class HandoffCurrentCandidateTests(unittest.TestCase):
    def test_candidate_passes_all_fail_closed_checks(self) -> None:
        report = validate()
        self.assertTrue(report["ok"], report["failed"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(report["confirmed_delta_vs_handoff_summary"], 0.0)
        self.assertTrue(all(report["runtime_checks"].values()))


if __name__ == "__main__":
    unittest.main()
