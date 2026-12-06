"""Tests for the final three-pass ARC3 adaptive candidate audit."""

from __future__ import annotations

import unittest

from src.audit_arc3_adaptive_candidate_three_pass import audit


class ThreePassAuditTests(unittest.TestCase):
    def test_all_three_passes_succeed(self) -> None:
        report = audit()
        self.assertTrue(report["ok"])
        self.assertEqual(report["failed_passes"], [])
        self.assertEqual(
            set(report["passes"]),
            {
                "pass_1_structure",
                "pass_2_runtime",
                "pass_3_deployment",
            },
        )
        self.assertFalse(report["remote_actions_performed"])


if __name__ == "__main__":
    unittest.main()
