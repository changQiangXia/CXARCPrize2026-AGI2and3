"""Tests for the evaluation-only 25-game adaptive-floor v1 control."""

from __future__ import annotations

import unittest

from src.validate_arc3_v1_public25_eval import validate


class V1Public25EvalTests(unittest.TestCase):
    def test_evaluation_copy_is_valid_but_not_submittable(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["evaluation_only"])
        self.assertTrue(report["ready_for_eval_push_request"])
        self.assertFalse(report["competition_submission_allowed"])


if __name__ == "__main__":
    unittest.main()
