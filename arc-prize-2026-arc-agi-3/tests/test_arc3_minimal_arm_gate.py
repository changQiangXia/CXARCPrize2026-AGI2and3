"""Tests for the preregistered minimal matched-arm gate."""

from __future__ import annotations

import unittest

from src.arc3_lab.experiments import RunRecord
from src.arc3_lab.panels import PanelRegistry
from src.arc3_minimal_arm_gate import build_records_report


def _records(
    scores: dict[str, list[float]],
    levels: dict[str, list[int]],
    *,
    prefix: str,
) -> list[RunRecord]:
    rows = []
    for game, values in scores.items():
        for index, score in enumerate(values):
            rows.append(
                RunRecord(
                    game_id=game,
                    pass_id=f"{prefix}-{index}",
                    score=score,
                    levels_completed=levels[game][index],
                    number_of_levels=3,
                    actions=100,
                    completion_tokens=1000,
                    wallclock_seconds=600,
                )
            )
    return rows


class MinimalArmGateTests(unittest.TestCase):
    def test_stage1_promotes_retry_only_when_all_gates_pass(self) -> None:
        games = list(PanelRegistry.load().get("stable_screen").games)
        levels = {game: [1, 1, 1, 1] for game in games}
        control = _records(
            {game: [10.0] * 4 for game in games},
            levels,
            prefix="control",
        )
        retry = _records(
            {game: [12.0] * 4 for game in games},
            levels,
            prefix="retry",
        )
        report = build_records_report(
            {
                "memory_control": control,
                "probe_reset_control": control,
                "retry_only": retry,
            },
            stage="stage1",
            minimum_passes=4,
            bootstrap_iterations=200,
        )
        self.assertEqual(
            report["decision"]["selected_finalist"],
            "retry_only",
        )
        self.assertTrue(report["decision"]["advance_to_stage2"])

    def test_level1_coverage_regression_blocks_promotion(self) -> None:
        games = list(PanelRegistry.load().get("stable_screen").games)
        control_levels = {game: [1, 1, 1, 1] for game in games}
        treatment_levels = {
            game: ([0, 1, 1, 1] if index == 0 else [1, 1, 1, 1])
            for index, game in enumerate(games)
        }
        control = _records(
            {game: [10.0] * 4 for game in games},
            control_levels,
            prefix="control",
        )
        retry = _records(
            {game: [12.0] * 4 for game in games},
            treatment_levels,
            prefix="retry",
        )
        report = build_records_report(
            {
                "memory_control": control,
                "probe_reset_control": control,
                "retry_only": retry,
            },
            stage="stage1",
            minimum_passes=4,
            bootstrap_iterations=200,
        )
        comparison = report["comparisons"][
            "probe_reset_control__vs__retry_only"
        ]
        self.assertFalse(comparison["promotion_ready"])
        self.assertIn(
            "level1_coverage",
            comparison["promotion_blockers"],
        )
        self.assertIsNone(report["decision"]["selected_finalist"])


if __name__ == "__main__":
    unittest.main()
