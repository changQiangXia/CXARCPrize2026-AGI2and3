"""Tests for matched-arm sample-size calibration."""

from __future__ import annotations

import unittest

from src.audit_arc3_matched_arm_power import simulate


class MatchedArmPowerTests(unittest.TestCase):
    def test_constant_zero_null_rejects_the_margin_gate(self) -> None:
        scores = {
            "game-a": [0.0] * 20,
            "game-b": [0.0] * 20,
        }
        report = simulate(
            scores,
            list(scores),
            levels_by_game={
                "game-a": [0.0] * 20,
                "game-b": [0.0] * 20,
            },
            passes_per_arm=4,
            n_splits=50,
            n_bootstraps=50,
            effects=(0.0, 1.0),
            seed=7,
        )
        self.assertEqual(
            report["null"]["gate_false_positive"],
            0.0,
        )
        self.assertEqual(
            report["effects"]["1"]["gate_margin_100"],
            1.0,
        )
        self.assertEqual(
            report["null"]["level_gate_false_positive"],
            0.0,
        )
        self.assertEqual(
            report["null"]["score_or_level_gate_false_positive"],
            0.0,
        )

    def test_requires_disjoint_pass_subsets(self) -> None:
        scores = {"game-a": [1.0] * 20}
        with self.assertRaises(ValueError):
            simulate(
                scores,
                ["game-a"],
                passes_per_arm=11,
                n_splits=10,
                n_bootstraps=10,
            )


if __name__ == "__main__":
    unittest.main()
