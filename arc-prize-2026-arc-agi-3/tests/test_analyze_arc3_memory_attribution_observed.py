"""Tests for completed ARC3 memory-attribution Stage-0 analysis."""

from __future__ import annotations

import unittest

from src.analyze_arc3_memory_attribution_observed import build_report


class MemoryAttributionObservedTests(unittest.TestCase):
    def test_complete_runs_preserve_panel_mismatch_failure(self) -> None:
        report = build_report(bootstrap_iterations=100, seed=0)
        preregistered = report["preregistered_stage0"]
        self.assertFalse(preregistered["passed"])
        self.assertFalse(preregistered["advance_to_four_passes"])
        self.assertEqual(
            preregistered["missing_games"],
            ["cd82", "dc22", "ls20"],
        )
        self.assertEqual(
            preregistered["extra_games"],
            ["ar25", "r11l", "sc25", "vc33"],
        )
        self.assertTrue(
            report["posthoc_observed10"]["stage0_safety_pass"]
        )
        self.assertAlmostEqual(
            report["posthoc_observed10"]["comparison"]["delta_rhae"],
            -3.5220545502742255,
        )
        self.assertFalse(report["decision"]["memory_on_supported"])
        self.assertFalse(
            report["decision"]["memory_off_rollback_supported"]
        )


if __name__ == "__main__":
    unittest.main()
