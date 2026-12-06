"""Tests for exact checkpoint retry-gate evaluation."""

from __future__ import annotations

import unittest

from src.audit_arc3_exact_conditional_retry import evaluate_gate


class ExactConditionalRetryTests(unittest.TestCase):
    def test_unconditional_resets_only_reachable_failed_runs(self) -> None:
        benchmark = {
            "base_actions_per_level": [25],
        }
        runs = [
            {
                "benchmark": benchmark,
                "level1_actions": 100,
                "level1_completed": True,
                "reached_140_before_completion": False,
                "checkpoint_features": None,
            },
            {
                "benchmark": benchmark,
                "level1_actions": 150,
                "level1_completed": True,
                "reached_140_before_completion": True,
                "checkpoint_features": {"x": 1},
            },
            {
                "benchmark": benchmark,
                "level1_actions": 80,
                "level1_completed": False,
                "reached_140_before_completion": False,
                "checkpoint_features": None,
            },
        ]
        report = evaluate_gate(
            {"game": runs},
            lambda features: True,
        )
        self.assertEqual(report["trigger_count"], 1)
        self.assertEqual(report["gated_count"], 1)
        self.assertEqual(report["retained_late_successes"], 0)

    def test_false_gate_retains_late_success(self) -> None:
        benchmark = {"base_actions_per_level": [25]}
        runs = [
            {
                "benchmark": benchmark,
                "level1_actions": 100,
                "level1_completed": True,
                "reached_140_before_completion": False,
                "checkpoint_features": None,
            },
            {
                "benchmark": benchmark,
                "level1_actions": 150,
                "level1_completed": True,
                "reached_140_before_completion": True,
                "checkpoint_features": {"x": 1},
            },
        ]
        report = evaluate_gate(
            {"game": runs},
            lambda features: False,
        )
        self.assertEqual(report["gated_count"], 0)
        self.assertEqual(report["retained_late_successes"], 1)


if __name__ == "__main__":
    unittest.main()
