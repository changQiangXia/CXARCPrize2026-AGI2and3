"""Tests for deterministic adaptive-toolkit helpers and installation."""

from __future__ import annotations

import unittest

from src.audit_arc3_adaptive_toolkit import audit, helper_checks, runtime_check


class AdaptiveToolkitAuditTests(unittest.TestCase):
    def test_helpers_are_deterministic_and_exact(self) -> None:
        result = helper_checks()
        self.assertTrue(all(result["checks"].values()), result)
        self.assertGreaterEqual(len(result["toggle_cases"]), 80)

    def test_runtime_patch_installs_all_helpers(self) -> None:
        result = runtime_check()
        self.assertTrue(result["ok"], result)
        self.assertTrue(result["status"]["installed"])
        self.assertEqual(result["status"]["tools"], 8)
        self.assertTrue(result["board_permission_replaced"])
        self.assertTrue(result["full_board_computation_allowed"])

    def test_combined_audit_passes(self) -> None:
        report = audit(output=None)
        self.assertTrue(report["ok"], report)


if __name__ == "__main__":
    unittest.main()
