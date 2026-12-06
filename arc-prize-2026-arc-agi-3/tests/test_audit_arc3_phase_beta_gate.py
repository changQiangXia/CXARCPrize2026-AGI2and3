"""Tests for the Beta-Bernoulli phase guard audit."""

from __future__ import annotations

import unittest

from src.audit_arc3_phase_beta_gate import summarize_effects


class PhaseBetaGateAuditTests(unittest.TestCase):
    def test_repeated_failure_support_reduces_potential_blocks(self) -> None:
        groups = {
            ("g", 1, "A", "UP", ()): ["hud_only", "noop", "noop"],
            ("g", 1, "B", "DOWN", ()): ["hud_only", "noop"],
            ("g", 1, "C", "LEFT", ()): ["noop"],
        }
        one = summarize_effects(groups, minimum_support=1)
        two = summarize_effects(groups, minimum_support=2)
        self.assertEqual(one["potential_redundant_actions"], 3)
        self.assertEqual(two["potential_redundant_actions"], 1)
        self.assertLessEqual(
            two["repeated_failure_groups"],
            one["repeated_failure_groups"],
        )

    def test_later_success_conflict_is_reported(self) -> None:
        groups = {
            ("g", 1, "A", "UP", ()): [
                "noop",
                "noop",
                "gameplay_change",
            ]
        }
        report = summarize_effects(groups, minimum_support=2)
        self.assertEqual(report["later_success_conflicts"], 1)


if __name__ == "__main__":
    unittest.main()
