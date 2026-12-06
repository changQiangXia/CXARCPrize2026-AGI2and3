"""Tests for the generated fail-open ARC3 non-regressive candidate."""

from __future__ import annotations

import unittest

from src.validate_arc3_nonregressive_candidate import validate


class NonregressiveCandidateValidatorTests(unittest.TestCase):
    def test_generated_candidate_is_engineering_ready(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_nonregression_run"])
        self.assertFalse(report["noninferiority_evaluated"])
        self.assertIsNone(report["noninferiority_passed"])
        self.assertFalse(report["local_panel_evaluation_performed"])
        self.assertEqual(report["confirmed_delta_vs_30_23"], 0.0)


if __name__ == "__main__":
    unittest.main()
