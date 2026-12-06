"""Regression tests for sparse-expert D4/color equivariance."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from src.arc2_code_pack_expert import expert_guess as code_pack_guess
from src.arc2_connector_assembly_expert import expert_guess as connector_guess
from src.stress_arc2_sparse_experts_transformed import _transform_task


ROOT = Path(__file__).resolve().parents[1]


def test_sparse_experts_are_orientation_and_color_equivariant() -> None:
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
    for seed in range(8):
        rotation = seed % 4
        transpose = bool(seed // 4)
        rng = np.random.RandomState(seed + 20261102)
        color_map = rng.permutation(10).tolist()

        connector_task = challenges["cbebaa4b"]
        for index in range(2):
            transformed, expected = _transform_task(
                connector_task,
                solutions["cbebaa4b"][index],
                rotation=rotation,
                transpose=transpose,
                color_map=color_map,
            )
            prediction, _ = connector_guess(
                transformed["train"],
                transformed["test"][index]["input"],
            )
            assert prediction == expected

        transformed, expected = _transform_task(
            challenges["f560132c"],
            solutions["f560132c"][1],
            rotation=rotation,
            transpose=transpose,
            color_map=color_map,
        )
        prediction, _ = code_pack_guess(
            transformed["train"],
            transformed["test"][1]["input"],
        )
        assert prediction == expected
