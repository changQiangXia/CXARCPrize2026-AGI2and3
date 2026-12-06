"""Tests for the ARC3 score non-inferiority gate."""

from __future__ import annotations

import unittest

from src.arc3_lab.experiments import RunRecord
from src.arc3_lab.panels import Panel
from src.arc3_nonregression_gate import evaluate_nonregression


PANEL = Panel(
    name="fixture",
    games=("a", "b", "c", "d"),
    role="test",
    training_allowed=False,
    metadata={},
)


def records(
    scores: list[float],
    *,
    levels: list[int] | None = None,
) -> list[RunRecord]:
    levels = levels or [2, 2, 2, 2]
    output = []
    for pass_index in range(2):
        for index, game in enumerate(PANEL.games):
            output.append(
                RunRecord(
                    game_id=game,
                    pass_id=f"p{pass_index}",
                    score=scores[index] + pass_index * 0.01,
                    levels_completed=levels[index],
                    number_of_levels=4,
                    actions=100,
                    completion_tokens=1000,
                    wallclock_seconds=10.0,
                    valid=True,
                )
            )
    return output


class NonregressionGateTests(unittest.TestCase):
    def test_small_stable_deficit_is_noninferior(self) -> None:
        report = evaluate_nonregression(
            records([20, 20, 20, 20]),
            records([19.8, 19.8, 19.8, 19.8]),
            PANEL,
            minimum_passes=2,
            margin_rhae=0.5,
            bootstrap_iterations=100,
        )
        self.assertTrue(report["noninferiority_passed"])
        self.assertFalse(report["superiority_observed"])

    def test_large_deficit_fails(self) -> None:
        report = evaluate_nonregression(
            records([20, 20, 20, 20]),
            records([18, 18, 18, 18]),
            PANEL,
            minimum_passes=2,
            margin_rhae=0.5,
            bootstrap_iterations=100,
        )
        self.assertFalse(report["noninferiority_passed"])
        self.assertIn(
            "rhae_confidence_lower_within_margin",
            report["failed"],
        )

    def test_two_level_loss_fails_even_when_score_is_close(self) -> None:
        report = evaluate_nonregression(
            records([20, 20, 20, 20], levels=[4, 2, 2, 2]),
            records([19.9, 20, 20, 20], levels=[2, 2, 2, 2]),
            PANEL,
            minimum_passes=2,
            margin_rhae=0.5,
            bootstrap_iterations=100,
        )
        self.assertFalse(report["noninferiority_passed"])
        self.assertIn("no_game_lost_two_levels", report["failed"])


if __name__ == "__main__":
    unittest.main()
