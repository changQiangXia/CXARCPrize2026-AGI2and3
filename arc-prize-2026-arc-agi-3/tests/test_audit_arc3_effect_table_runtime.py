"""Tests for real sandbox behavior of effect_table."""

from __future__ import annotations

import unittest

from src.audit_arc3_effect_table_runtime import run_checks


class EffectTableRuntimeTests(unittest.TestCase):
    def test_repeat_and_novel_evidence_are_exact(self) -> None:
        report = run_checks()
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["repeat_result"]["status"], "repeat")
        self.assertEqual(
            report["repeat_result"]["observed_actions"],
            {"UP": {"count": 1, "effects": ["noop"]}},
        )
        self.assertEqual(
            report["repeat_result"]["untried_valid_actions"],
            ["DOWN", "LEFT", "RIGHT", "SPACE"],
        )
        self.assertEqual(report["novel_result"]["status"], "novel")


if __name__ == "__main__":
    unittest.main()
