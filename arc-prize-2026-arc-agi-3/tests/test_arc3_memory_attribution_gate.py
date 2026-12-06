"""Tests for memory attribution score and Stage-0 gates."""

from __future__ import annotations

import copy
import unittest

from src.arc3_lab.experiments import RunRecord
from src.arc3_lab.panels import PanelRegistry
from src.arc3_memory_attribution_gate import build_records_report
from src.arc3_memory_attribution_stage0_gate import build_stage0_report


def _records(
    value: float,
    *,
    prefix: str,
    passes: int = 4,
) -> list[RunRecord]:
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
        for index in range(passes)
    ]


def _telemetry() -> dict:
    return {
        "control": {
            "config": {"enabled": False},
            "status": {
                "installed": False,
                "enabled": False,
                "reason": "disabled_by_config",
            },
        },
        "memory_on": {
            "config": {"enabled": True},
            "status": {
                "installed": True,
                "enabled": True,
                "reason": "patched",
            },
            "metrics": {"levels_recorded": 3},
        },
    }


class MemoryAttributionGateTests(unittest.TestCase):
    def test_selects_memory_on_only_with_score_and_activation(self) -> None:
        report = build_records_report(
            {
                "control": _records(10.0, prefix="c"),
                "memory_on": _records(14.0, prefix="m"),
            },
            telemetry=_telemetry(),
            bootstrap_iterations=200,
        )
        self.assertTrue(report["telemetry_ok"])
        self.assertTrue(report["decision"]["memory_on_supported"])
        self.assertEqual(
            report["decision"]["selected_finalist"],
            "memory_on",
        )

    def test_detects_memory_off_rollback_signal(self) -> None:
        report = build_records_report(
            {
                "control": _records(14.0, prefix="c"),
                "memory_on": _records(10.0, prefix="m"),
            },
            telemetry=_telemetry(),
            bootstrap_iterations=200,
        )
        self.assertTrue(
            report["decision"]["memory_off_rollback_signal"]
        )
        self.assertIsNone(report["decision"]["selected_finalist"])

    def test_stage0_requires_both_activation_states(self) -> None:
        valid = build_stage0_report(
            {
                "control": _records(10.0, prefix="c", passes=1),
                "memory_on": _records(10.0, prefix="m", passes=1),
            },
            telemetry=_telemetry(),
            bootstrap_iterations=100,
        )
        invalid_telemetry = copy.deepcopy(_telemetry())
        invalid_telemetry["control"]["status"]["enabled"] = True
        invalid = build_stage0_report(
            {
                "control": _records(10.0, prefix="c", passes=1),
                "memory_on": _records(10.0, prefix="m", passes=1),
            },
            telemetry=invalid_telemetry,
            bootstrap_iterations=100,
        )
        self.assertTrue(valid["decision"]["advance_to_four_passes"])
        self.assertFalse(invalid["decision"]["advance_to_four_passes"])


if __name__ == "__main__":
    unittest.main()
