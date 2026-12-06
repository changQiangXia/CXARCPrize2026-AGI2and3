"""Tests for combined ARC3 deterministic-policy installation."""

from __future__ import annotations

import unittest

from src.verify_arc3_composite_integration import verify


class CompositeIntegrationTests(unittest.TestCase):
    def test_all_hooks_coexist_without_bypassing_guard_path(self) -> None:
        report = verify()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(
            report["checks"]["top3_prior_in_system_prompt"]
        )
        self.assertTrue(
            report["checks"]["goal_predicate_evaluated_without_support_error"]
        )
        self.assertTrue(report["checks"]["no_action_executed"])


if __name__ == "__main__":
    unittest.main()
