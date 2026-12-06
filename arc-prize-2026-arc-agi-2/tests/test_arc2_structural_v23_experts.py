from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from src.arc2_structural_v23_experts import expert_guess


ROOT = Path(__file__).resolve().parents[1]


def test_known_channel_and_diagonal_experts_are_exact() -> None:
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
    expected_models = {
        "b9e38dc0": [("channel",)],
        "db695cfb": [("diagonal", 1, 6)],
    }
    for task_id, models in expected_models.items():
        query = challenges[task_id]["test"][0]["input"]
        prediction, diagnostics = expert_guess(
            challenges[task_id]["train"],
            query,
        )
        assert prediction is not None
        assert np.array_equal(
            np.asarray(prediction),
            np.asarray(solutions[task_id][0]),
        )
        assert diagnostics["models"] == models
        assert diagnostics["loo"] == len(challenges[task_id]["train"])


def test_nonmatching_task_abstains() -> None:
    train = [
        {
            "input": [[0, 1], [0, 0]],
            "output": [[1, 1], [1, 1]],
        },
        {
            "input": [[0, 2], [0, 0]],
            "output": [[2, 2], [2, 2]],
        },
    ]
    prediction, diagnostics = expert_guess(train, [[0, 1], [0, 0]])
    assert prediction is None
    assert diagnostics["status"] == "abstain"
