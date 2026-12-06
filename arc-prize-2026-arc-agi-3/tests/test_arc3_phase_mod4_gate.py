"""Tests for the fail-closed mod-4 phase-key result gate."""

from __future__ import annotations

import copy
import unittest

from src.arc3_lab.experiments import RunRecord
from src.arc3_lab.panels import PanelRegistry
from src.arc3_phase_mod4_gate import build_records_report


def _records(value: float, *, prefix: str) -> list[RunRecord]:
    panel = PanelRegistry.load().get("stable_screen")
    return [
        RunRecord(
            game_id=game,
            pass_id=f"{prefix}-{index}",
            score=value,
            levels_completed=1,
            number_of_levels=3,
            actions=100,
            completion_tokens=1000,
            wallclock_seconds=600,
        )
        for game in panel.games
        for index in range(4)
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
            "state": {"phase_failure_keys": 4},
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
            "state": {"phase_failure_keys": 7},
            "metrics": {
                "phase_failure_blocks": 5,
                "phase_failure_overrides": 2,
                "phase_failure_successful_overrides": 1,
                "phase_failure_witness_hints": 0,
                "phase_failure_fallback_hints": 0,
            },
        },
    }


class PhaseMod4GateTests(unittest.TestCase):
    def test_selects_mod4_only_with_score_and_telemetry(self) -> None:
        report = build_records_report(
            {
                "control": _records(10.0, prefix="c"),
                "action_phase4": _records(14.0, prefix="m"),
            },
            telemetry=_telemetry(),
            bootstrap_iterations=200,
        )
        self.assertTrue(report["decision"]["score_gate_supported"])
        self.assertTrue(report["telemetry_ok"])
        self.assertEqual(
            report["decision"]["selected_finalist"],
            "action_phase4",
        )

    def test_rejects_missing_or_unrelated_telemetry(self) -> None:
        invalid = copy.deepcopy(_telemetry())
        invalid["action_phase4"]["config"][
            "phase_failure_key_mode"
        ] = "context"
        invalid["action_phase4"]["config"][
            "phase_failure_hints"
        ] = True
        report = build_records_report(
            {
                "control": _records(10.0, prefix="c"),
                "action_phase4": _records(14.0, prefix="m"),
            },
            telemetry=invalid,
            bootstrap_iterations=200,
        )
        self.assertTrue(report["decision"]["score_gate_supported"])
        self.assertFalse(report["telemetry_ok"])
        self.assertIsNone(report["decision"]["selected_finalist"])


if __name__ == "__main__":
    unittest.main()
