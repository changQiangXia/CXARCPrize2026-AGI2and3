"""Tests for one-pass task-LOO scoring."""

from __future__ import annotations

import numpy as np

from src.audit_arc2_task_loo_a_only import _score


def test_score_is_task_normalized() -> None:
    solutions = {
        "two": [[[1]], [[2]]],
        "one": [[[3]]],
    }
    submission = {
        "two": [
            {"attempt_1": [[1]], "attempt_2": [[9]]},
            {"attempt_1": [[9]], "attempt_2": [[9]]},
        ],
        "one": [
            {"attempt_1": [[9]], "attempt_2": [[3]]},
        ],
    }
    score, solved = _score(submission, solutions)
    assert abs(score - 75.0) < 1e-9
    assert solved == {"two_0", "one_0"}


def test_score_uses_either_attempt() -> None:
    solutions = {"task": [[[0, 1]]]}
    submission = {
        "task": [
            {
                "attempt_1": np.array([[9, 9]]).tolist(),
                "attempt_2": np.array([[0, 1]]).tolist(),
            }
        ]
    }
    score, solved = _score(submission, solutions)
    assert score == 100.0
    assert solved == {"task_0"}
