"""Tests for synthetic ARC3 drift-recovery policy scenarios."""

from __future__ import annotations

import unittest

from src.simulate_arc3_drift_policy import run_scenarios


class DriftPolicySimulationTests(unittest.TestCase):
    def test_all_policy_scenarios_pass(self) -> None:
        report = run_scenarios()
        self.assertTrue(report["ok"])
        for detail in report["scenarios"].values():
            self.assertTrue(detail["passed"])


if __name__ == "__main__":
    unittest.main()
