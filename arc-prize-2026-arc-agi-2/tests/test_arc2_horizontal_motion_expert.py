"""Tests for the horizontal framed-object motion expert."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

from src.arc2_horizontal_motion_expert import (
    Abstain,
    predict_candidates,
)


ROOT = Path(__file__).resolve().parents[1]


class HorizontalMotionExpertTests(unittest.TestCase):
    def test_solves_public_b5ca_without_task_id(self) -> None:
        challenges = json.loads(
            (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text(
                encoding="utf-8"
            )
        )
        solutions = json.loads(
            (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text(
                encoding="utf-8"
            )
        )
        task = challenges["b5ca7ac4"]
        prediction = predict_candidates(task)[0]
        self.assertTrue(
            np.array_equal(prediction, np.asarray(solutions["b5ca7ac4"][0]))
        )

    def test_solves_transformed_stress_task_without_task_id(self) -> None:
        panel = ROOT / "research" / "woguoat_pixel_stress_panel" / "input"
        challenges = json.loads(
            (panel / "arc-agi_evaluation_challenges.json").read_text(
                encoding="utf-8"
            )
        )
        solutions = json.loads(
            (panel / "arc-agi_evaluation_solutions.json").read_text(
                encoding="utf-8"
            )
        )
        task = challenges["tx17fafab979"]
        prediction = predict_candidates(task)[0]
        self.assertTrue(
            np.array_equal(
                prediction,
                np.asarray(solutions["tx17fafab979"][0]),
            )
        )

    def test_abstains_when_a_demonstration_is_not_reproduced(self) -> None:
        task = {
            "train": [
                {
                    "input": [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
                    "output": [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
                }
            ],
            "test": [{"input": [[0, 0, 0], [0, 0, 0], [0, 0, 0]]}],
        }
        with self.assertRaises(Abstain):
            predict_candidates(task)


if __name__ == "__main__":
    unittest.main()

