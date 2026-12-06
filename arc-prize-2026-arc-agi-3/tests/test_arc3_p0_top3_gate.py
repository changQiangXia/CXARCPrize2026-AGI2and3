"""Tests for the minimal P0 top3 score and telemetry gate."""

from __future__ import annotations

import copy
import unittest

from src.arc3_lab.experiments import RunRecord
from src.arc3_lab.panels import PanelRegistry
from src.arc3_p0_top3_gate import build_records_report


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
                "active_injection_prompts": 4,
                "max_block_chars": 4070,
            }
        },
    }


class P0Top3GateTests(unittest.TestCase):
    def test_selects_top3_with_score_and_adoption_telemetry(self) -> None:
        report = build_records_report(
            {
                "control": _records(10.0, prefix="c"),
                "top3_on": _records(14.0, prefix="t"),
            },
            telemetry=_telemetry(),
            bootstrap_iterations=200,
        )
        self.assertTrue(report["decision"]["score_gate_supported"])
        self.assertTrue(report["telemetry_ok"])
        self.assertEqual(
            report["decision"]["selected_finalist"],
            "top3_on",
        )

    def test_rejects_unactivated_or_unbounded_prior(self) -> None:
        invalid = copy.deepcopy(_telemetry())
        invalid["top3_on"]["memory"]["active_injection_prompts"] = 0
        invalid["top3_on"]["memory"]["max_block_chars"] = 9000
        report = build_records_report(
            {
                "control": _records(10.0, prefix="c"),
                "top3_on": _records(14.0, prefix="t"),
            },
            telemetry=invalid,
            bootstrap_iterations=200,
        )
        self.assertTrue(report["decision"]["score_gate_supported"])
        self.assertFalse(report["telemetry_ok"])
        self.assertIsNone(report["decision"]["selected_finalist"])


if __name__ == "__main__":
    unittest.main()
