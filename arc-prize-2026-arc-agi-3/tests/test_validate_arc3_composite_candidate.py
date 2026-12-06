"""Tests for the generated ARC3 deterministic composite candidate."""

from __future__ import annotations

import unittest

from src.validate_arc3_composite_candidate import validate


class CompositeCandidateValidatorTests(unittest.TestCase):
    def test_generated_candidate_passes(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_to_schedule_local_screen"])
        self.assertFalse(report["local_panel_evaluation_performed"])
        self.assertFalse(report["local_screen_passed"])
        self.assertFalse(report["ready_for_remote_dev"])
        self.assertEqual(report["confirmed_delta_vs_30_23"], 0.0)


if __name__ == "__main__":
    unittest.main()
