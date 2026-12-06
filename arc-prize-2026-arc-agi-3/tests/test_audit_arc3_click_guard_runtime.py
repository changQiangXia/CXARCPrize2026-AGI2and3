"""Tests for real sandbox behavior of the H84 click guard."""

from __future__ import annotations

import unittest

from src.audit_arc3_click_guard_runtime import run_checks


class ClickGuardRuntimeTests(unittest.TestCase):
    def test_guard_executes_ten_then_refuses_eleventh(self) -> None:
        report = run_checks()
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["loop_host_calls"], 10)
        self.assertEqual(report["loop_action_results"], 10)
        self.assertIn("already executed 10 times", report["loop_error"])
        self.assertEqual(report["ten_then_one_host_calls"], 1)
        self.assertEqual(report["oversize_batch_host_calls"], 0)


if __name__ == "__main__":
    unittest.main()
