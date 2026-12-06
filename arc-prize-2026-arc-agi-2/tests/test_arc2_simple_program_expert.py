"""Tests for the strict simple-program portfolio."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

from src.arc2_simple_program_expert import predict_candidates


ROOT = Path(__file__).resolve().parents[1]


class SimpleProgramExpertTests(unittest.TestCase):
    def test_provided_test_split_has_positive_coverage(self) -> None:
        challenges = json.loads(
            (ROOT / "input" / "arc-agi_test_challenges.json").read_text(
                encoding="utf-8"
            )
        )
        solutions = json.loads(
            (ROOT / "input" / "arc-agi_training_solutions.json").read_text(
                encoding="utf-8"
            )
        )
        exact = []
        for task_id, task in challenges.items():
            try:
                predictions = predict_candidates(task)
            except Exception:
                continue
            expected = solutions[task_id]
            if len(predictions) == len(expected) and all(
                np.array_equal(prediction, np.asarray(answer))
                for prediction, answer in zip(
                    predictions,
                    expected,
                    strict=True,
                )
            ):
                exact.append(task_id)
        self.assertCountEqual(
            exact,
            {
                "0d3d703e",
                "08ed6ac7",
                "1cf80156",
                "1f85a75f",
                "1e0a9b12",
                "3906de3d",
                "3c9b0459",
            },
        )


if __name__ == "__main__":
    unittest.main()
