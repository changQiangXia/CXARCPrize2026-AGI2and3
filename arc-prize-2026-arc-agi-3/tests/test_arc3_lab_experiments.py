"""Tests for panels, paired comparisons, and repeated-pass plans."""

from __future__ import annotations

import tempfile
import unittest
import json
from pathlib import Path

from src.arc3_lab.experiments import (
    ExperimentError,
    RunMatrix,
    RunRecord,
    clean_terminal_state,
    paired_comparison,
    records_from_evaluation_report,
    records_from_scorecard,
    summarize,
)
from src.arc3_lab.panels import DEFAULT_PANELS, PanelRegistry


def records(
    scores: dict[str, list[float]],
    levels: dict[str, list[int]],
    *,
    prefix: str,
) -> list[RunRecord]:
    output = []
    for game, game_scores in scores.items():
        for index, score in enumerate(game_scores):
            output.append(
                RunRecord(
                    game_id=game,
                    pass_id=f"{prefix}-{index}",
                    score=score,
                    levels_completed=levels[game][index],
                    number_of_levels=3,
                    actions=100,
                    completion_tokens=10_000,
                    wallclock_seconds=600,
                )
            )
    return output


class PanelTests(unittest.TestCase):
    def test_locked_panel_sizes_and_disjointness(self) -> None:
        registry = PanelRegistry.load(DEFAULT_PANELS)
        self.assertEqual(len(registry.get("public_full").games), 25)
        self.assertEqual(len(registry.get("dev_default_10").games), 10)
        self.assertEqual(len(registry.get("stable_screen").games), 9)
        self.assertEqual(len(registry.get("hard_tail").games), 6)
        self.assertEqual(len(registry.get("parametric_25").games), 25)
        self.assertEqual(len(registry.get("skyfall_generated").games), 11)
        self.assertFalse(
            set(registry.get("stable_screen").games)
            & set(registry.get("hard_tail").games)
        )
        self.assertEqual(
            set(registry.get("dev_default_10").games),
            set(registry.get("public_full").games)
            - {
                "bp35",
                "cd82",
                "cn04",
                "dc22",
                "g50t",
                "ka59",
                "lf52",
                "ls20",
                "m0r0",
                "s5i5",
                "sk48",
                "sp80",
                "su15",
                "tn36",
                "wa30",
            },
        )
        self.assertFalse(registry.get("parametric_25").training_allowed)
        self.assertFalse(registry.get("skyfall_generated").training_allowed)


class ComparisonTests(unittest.TestCase):
    def test_crashed_states_are_invalid(self) -> None:
        self.assertFalse(clean_terminal_state("crashed"))
        self.assertFalse(clean_terminal_state("ERROR"))
        self.assertTrue(clean_terminal_state("gave_up"))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "report.json"
            path.write_text(
                json.dumps(
                    {
                        "games": [
                            {
                                "game_id": "aa00-deadbeef",
                                "state": "crashed",
                                "rhae": 12.0,
                                "levels_completed": 1,
                                "number_of_levels": 3,
                                "actions": 10,
                            }
                        ]
                    }
                )
            )
            records = records_from_evaluation_report(path)
        self.assertEqual(len(records), 1)
        self.assertFalse(records[0].valid)

    def test_paired_comparison_pass_and_summary(self) -> None:
        registry = PanelRegistry.load()
        panel = registry.get("stable_screen")
        games = list(panel.games[:3])
        control = records(
            {game: [10.0, 10.0] for game in games},
            {game: [1, 1] for game in games},
            prefix="c",
        )
        treatment = records(
            {game: [12.0, 12.0] for game in games},
            {game: [1, 1] for game in games},
            prefix="t",
        )
        summary = summarize(control, panel)
        self.assertLess(summary["games"], len(panel.games))
        report = paired_comparison(
            control,
            treatment,
            panel,
            mde=1.0,
            minimum_passes=2,
            bootstrap_iterations=200,
        )
        self.assertEqual(report["verdict"], "pass")
        self.assertAlmostEqual(report["delta_rhae"], 2.0)
        self.assertEqual(report["minimum_passes"], 2)

    def test_insufficient_passes(self) -> None:
        registry = PanelRegistry.load()
        panel = registry.get("stable_screen")
        game = panel.games[0]
        control = records({game: [10.0]}, {game: [1]}, prefix="c")
        treatment = records({game: [12.0]}, {game: [1]}, prefix="t")
        report = paired_comparison(
            control,
            treatment,
            panel,
            minimum_passes=2,
            bootstrap_iterations=100,
        )
        self.assertEqual(report["verdict"], "insufficient_passes")

    def test_run_matrix_round_trip_and_duplicate_guard(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            run_a = root / "run-a"
            run_b = root / "run-b"
            run_a.mkdir()
            run_b.mkdir()
            plan = RunMatrix("unit", "stable_screen", 2)
            plan.record("control", "p0", run_a)
            plan.record("treatment", "p0", run_b)
            path = root / "plan.json"
            plan.save(path)
            loaded = RunMatrix.load(path)
            self.assertEqual(loaded.status()["variants"]["control"]["recorded"], 1)
            with self.assertRaises(ExperimentError):
                loaded.record("control", "p0", run_b)

    def test_scorecard_ingestion(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "scorecard.json"
            path.write_text(
                json.dumps(
                    {
                        "environments": [
                            {
                                "id": "aa00-deadbeefs10000",
                                "level_count": 3,
                                "score": 0.0,
                                "actions": 4,
                                "levels_completed": 1,
                                "runs": [
                                    {
                                        "guid": "run-1",
                                        "score": 12.5,
                                        "actions": 4,
                                        "levels_completed": 1,
                                        "state": "NOT_FINISHED",
                                        "level_actions": [4, 0, 0],
                                        "level_baseline_actions": [4, 8, 8],
                                    }
                                ],
                            }
                        ]
                    }
                )
            )
            records = records_from_scorecard(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].game_id, "aa00")
        self.assertEqual(records[0].score, 12.5)
        self.assertEqual(records[0].levels_completed, 1)

    def test_scorecard_crash_is_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "scorecard.json"
            path.write_text(
                json.dumps(
                    {
                        "environments": [
                            {
                                "id": "aa00-deadbeef",
                                "level_count": 3,
                                "runs": [
                                    {
                                        "guid": "run-crash",
                                        "state": "CRASHED",
                                    }
                                ],
                            }
                        ]
                    }
                )
            )
            records = records_from_scorecard(path)
        self.assertEqual(len(records), 1)
        self.assertFalse(records[0].valid)


if __name__ == "__main__":
    unittest.main()
