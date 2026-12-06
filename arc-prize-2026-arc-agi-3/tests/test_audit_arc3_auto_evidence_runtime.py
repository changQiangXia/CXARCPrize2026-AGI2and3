"""Tests for automatic repeated-state evidence injection."""

from __future__ import annotations

import unittest

from src.audit_arc3_auto_evidence_runtime import run_checks


class AutoEvidenceRuntimeTests(unittest.TestCase):
    def test_evidence_is_injected_only_on_repeated_state(self) -> None:
        report = run_checks()
        self.assertTrue(report["ok"], report)
        self.assertTrue(report["repeat_has_evidence"])
        self.assertTrue(report["repeat_effect_exact"])
        self.assertTrue(report["repeat_untried_exact"])
        self.assertFalse(report["novel_has_evidence"])
        self.assertTrue(report["scoring_prefix_present"])


if __name__ == "__main__":
    unittest.main()
