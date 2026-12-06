"""Tests for optional-tool risk-controlled abstention."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.arc3_tool_risk_control import (
    ToolRiskController,
    detected_tools,
    install,
    wilson_lower_bound,
)


class FakeSandbox:
    def __init__(self) -> None:
        self.calls = 0
        self.fail = False

    def run_sandboxed_python(self, code, *_args, **_kwargs):
        self.calls += 1
        return {
            "error": "failed" if self.fail else "",
            "result": 1,
            "stdout": "",
            "stderr": "",
            "action_results": [],
        }


class ToolRiskControlTests(unittest.TestCase):
    def test_detects_optional_helpers_only(self) -> None:
        self.assertEqual(
            detected_tools("candidate_actions()\naction(['ACTION1'])"),
            ["candidate_actions"],
        )
        self.assertEqual(detected_tools("action(['ACTION1'])"), [])

    def test_wilson_bound_increases_with_failure_rate(self) -> None:
        self.assertEqual(wilson_lower_bound(0, 3), 0.0)
        self.assertGreater(wilson_lower_bound(2, 3), 0.1)

    def test_repeated_failures_abstain_before_break_baseline_path(self) -> None:
        sandbox = FakeSandbox()
        sandbox.fail = True
        ticks = iter([0.0, 1.0] * 20)
        with tempfile.TemporaryDirectory() as directory:
            status_path = Path(directory) / "tool_risk.json"
            status = install(
                sandbox,
                latency_limits={"candidate_actions": 5.0},
                failure_budget=0.1,
                minimum_calls=3,
                status_path=status_path,
                clock=lambda: next(ticks),
            )
            self.assertTrue(status["installed"])
            for _ in range(3):
                result = sandbox.run_sandboxed_python(
                    "candidate_actions()"
                )
                self.assertEqual(result["error"], "failed")
            abstained = sandbox.run_sandboxed_python(
                "candidate_actions()"
            )
            self.assertIn(
                "candidate_actions",
                abstained["tool_risk_abstained"],
            )
            self.assertEqual(sandbox.calls, 3)
            self.assertTrue(status_path.is_file())

    def test_baseline_code_is_not_counted_as_optional_tool(self) -> None:
        controller = ToolRiskController(
            latency_limits={"candidate_actions": 5.0},
            failure_budget=0.1,
            minimum_calls=1,
        )
        controller.record(
            detected_tools("action(['ACTION1'])"),
            elapsed_seconds=100.0,
            failed=True,
        )
        self.assertEqual(controller.stats, {})

    def test_latency_drift_abstains_before_hard_failures(self) -> None:
        controller = ToolRiskController(
            latency_limits={"candidate_actions": 5.0},
            failure_budget=1.0,
            minimum_calls=10,
            drift_window=5,
            drift_fraction=0.8,
            drift_min_calls=5,
        )
        for _ in range(5):
            controller.record(
                ["candidate_actions"],
                elapsed_seconds=4.2,
                failed=False,
            )
        entry = controller.stats["candidate_actions"]
        self.assertTrue(entry["drift_detected"])
        self.assertIn("candidate_actions", controller.blocked)

    def test_drift_block_resets_after_exponential_cooldown(self) -> None:
        now = [0.0]
        controller = ToolRiskController(
            latency_limits={"candidate_actions": 5.0},
            failure_budget=1.0,
            minimum_calls=10,
            drift_window=5,
            drift_fraction=0.8,
            drift_min_calls=5,
            drift_cooldown_seconds=10.0,
            drift_max_cooldown_seconds=20.0,
            clock=lambda: now[0],
        )
        for _ in range(5):
            controller.record(
                ["candidate_actions"],
                elapsed_seconds=4.2,
                failed=False,
            )
        self.assertEqual(
            controller.blocked_tools("candidate_actions()"),
            ["candidate_actions"],
        )
        now[0] = 10.0
        self.assertEqual(
            controller.blocked_tools("candidate_actions()"),
            [],
        )
        self.assertEqual(
            controller.stats["candidate_actions"]["cooldown_seconds"],
            20.0,
        )
        for _ in range(5):
            controller.record(
                ["candidate_actions"],
                elapsed_seconds=4.2,
                failed=False,
            )
        now[0] = 29.0
        self.assertEqual(
            controller.blocked_tools("candidate_actions()"),
            ["candidate_actions"],
        )
        now[0] = 30.0
        self.assertEqual(
            controller.blocked_tools("candidate_actions()"),
            [],
        )

    def test_failure_budget_block_does_not_expire_with_time(self) -> None:
        now = [0.0]
        controller = ToolRiskController(
            latency_limits={"candidate_actions": 5.0},
            failure_budget=0.0,
            minimum_calls=1,
            drift_cooldown_seconds=1.0,
            clock=lambda: now[0],
        )
        controller.record(
            ["candidate_actions"],
            elapsed_seconds=8.0,
            failed=True,
        )
        now[0] = 10_000.0
        self.assertEqual(
            controller.blocked_tools("candidate_actions()"),
            ["candidate_actions"],
        )


if __name__ == "__main__":
    unittest.main()
