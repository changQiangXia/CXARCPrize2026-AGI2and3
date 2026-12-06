"""Tests for the one-pass/arm mod-4 phase-key gate."""

from __future__ import annotations

import copy
import unittest

from src.arc3_lab.experiments import RunRecord
from src.arc3_lab.panels import PanelRegistry
from src.arc3_phase_mod4_stage0_gate import build_stage0_report


def _records(prefix: str) -> list[RunRecord]:
    panel = PanelRegistry.load().get("stable_screen")
    return [
        RunRecord(
            game_id=game,
            pass_id=f"{prefix}-0",
            score=10.0,
            levels_completed=1,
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
            "config": {
                "phase_failure_key_mode": "context",
                "phase_failure_history": 3,
                "phase_failure_hints": False,
                "immediate_repeat_latch": False,
                "first_action_guard": False,
            },
            "state": {"phase_failure_keys": 2},
            "metrics": {
                "phase_failure_witness_hints": 0,
                "phase_failure_fallback_hints": 0,
            },
        },
        "action_phase4": {
            "config": {
                "phase_failure_key_mode": "action_phase",
                "phase_failure_phase_period": 4,
                "phase_failure_history": 3,
                "phase_failure_hints": False,
                "immediate_repeat_latch": False,
                "first_action_guard": False,
            },
            "state": {"phase_failure_keys": 3},
            "metrics": {
                "phase_failure_blocks": 2,
                "phase_failure_overrides": 1,
                "phase_failure_successful_overrides": 0,
                "phase_failure_witness_hints": 0,
                "phase_failure_fallback_hints": 0,
            },
        },
    }


class PhaseMod4Stage0GateTests(unittest.TestCase):
    def test_advances_when_phase_key_is_active_and_safe(self) -> None:
        report = build_stage0_report(
            {
                "control": _records("c"),
                "action_phase4": _records("m"),
            },
            telemetry=_telemetry(),
            bootstrap_iterations=100,
        )
        self.assertTrue(report["decision"]["advance_to_four_passes"])
        self.assertFalse(report["decision"]["score_gate_evaluated"])

    def test_rejects_inactive_or_context_treatment(self) -> None:
        telemetry = copy.deepcopy(_telemetry())
        telemetry["action_phase4"]["config"][
            "phase_failure_key_mode"
        ] = "context"
        telemetry["action_phase4"]["metrics"][
            "phase_failure_blocks"
        ] = 0
        report = build_stage0_report(
            {
                "control": _records("c"),
                "action_phase4": _records("m"),
            },
            telemetry=telemetry,
            bootstrap_iterations=100,
        )
        self.assertFalse(report["decision"]["advance_to_four_passes"])


if __name__ == "__main__":
    unittest.main()
