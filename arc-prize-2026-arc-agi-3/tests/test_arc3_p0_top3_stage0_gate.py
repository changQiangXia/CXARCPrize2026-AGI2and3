"""Tests for the one-pass/arm P0 top3 readiness gate."""

from __future__ import annotations

import copy
import unittest

from src.arc3_lab.experiments import RunRecord
from src.arc3_lab.panels import PanelRegistry
from src.arc3_p0_top3_stage0_gate import build_stage0_report


def _records(
    *,
    prefix: str,
    levels: int = 1,
) -> list[RunRecord]:
    panel = PanelRegistry.load().get("stable_screen")
    return [
        RunRecord(
            game_id=game,
            pass_id=f"{prefix}-0",
            score=10.0,
            levels_completed=levels,
            number_of_levels=3,
            actions=100,
            completion_tokens=1000,
            wallclock_seconds=600,
        )
        for game in panel.games
    ]


def _telemetry() -> dict:
    return {
        "control": {
            "memory": {
                "installed": True,
                "enabled": True,
                "action_prior": False,
                "active_injection_prompts": 0,
                "max_block_chars": 4000,
            }
        },
        "top3_on": {
            "memory": {
                "installed": True,
                "enabled": True,
                "action_prior": True,
                "action_prior_limit": 3,
                "action_prior_min_actions": 30,
                "active_injection_prompts": 2,
                "max_block_chars": 4070,
            }
        },
    }


class Top3Stage0GateTests(unittest.TestCase):
    def test_advances_only_when_telemetry_and_safety_pass(self) -> None:
        report = build_stage0_report(
            {
                "control": _records(prefix="c"),
                "top3_on": _records(prefix="t"),
            },
            telemetry=_telemetry(),
            bootstrap_iterations=100,
        )
        self.assertTrue(report["decision"]["advance_to_four_passes"])
        self.assertFalse(report["decision"]["score_gate_evaluated"])

    def test_rejects_inactive_prior(self) -> None:
        telemetry = copy.deepcopy(_telemetry())
        telemetry["top3_on"]["memory"]["active_injection_prompts"] = 0
        report = build_stage0_report(
            {
                "control": _records(prefix="c"),
                "top3_on": _records(prefix="t"),
            },
            telemetry=telemetry,
            bootstrap_iterations=100,
        )
        self.assertFalse(report["decision"]["advance_to_four_passes"])
        self.assertFalse(
            report["stage0_checks"]["treatment_injects_prior"]
        )


if __name__ == "__main__":
    unittest.main()
