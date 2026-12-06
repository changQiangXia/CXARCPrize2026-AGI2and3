"""Tests for the phase-guard factorial result gate."""

from __future__ import annotations

import unittest

from src.arc3_lab.experiments import RunRecord
from src.arc3_lab.panels import PanelRegistry
from src.arc3_phase_guard_gate import build_records_report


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


class PhaseGuardGateTests(unittest.TestCase):
    def test_selects_combined_when_guard_and_retry_both_add(self) -> None:
        report = build_records_report(
            {
                "probe_guard_off": _records(10.0, prefix="p0"),
                "probe_guard_on": _records(12.0, prefix="p1"),
                "retry_guard_off": _records(12.0, prefix="r0"),
                "retry_guard_on": _records(14.0, prefix="r1"),
            },
            bootstrap_iterations=200,
        )
        self.assertEqual(
            report["decision"]["selected_finalist"],
            "retry_guard_on",
        )
        self.assertTrue(
            report["decision"]["phase_guard_after_retry_supported"]
        )

    def test_retains_retry_control_when_guard_adds_nothing(self) -> None:
        report = build_records_report(
            {
                "probe_guard_off": _records(10.0, prefix="p0"),
                "probe_guard_on": _records(10.0, prefix="p1"),
                "retry_guard_off": _records(12.0, prefix="r0"),
                "retry_guard_on": _records(12.0, prefix="r1"),
            },
            bootstrap_iterations=200,
        )
        self.assertEqual(
            report["decision"]["selected_finalist"],
            "retry_guard_off",
        )
        self.assertFalse(
            report["decision"]["phase_guard_after_retry_supported"]
        )


if __name__ == "__main__":
    unittest.main()
