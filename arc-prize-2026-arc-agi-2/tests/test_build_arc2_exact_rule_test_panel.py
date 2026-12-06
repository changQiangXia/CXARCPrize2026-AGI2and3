from __future__ import annotations

import pytest

from src.build_arc2_exact_rule_test_panel import select_tasks


class FakeRules:
    @staticmethod
    def exact_predictions(task, test_input):
        return {"rule": test_input} if test_input == [[1]] else {}


def _task(outputs: int):
    return {
        "train": [{"input": [[1]], "output": [[1]]}],
        "test": [{"input": [[1]]} for _ in range(outputs)],
    }


def test_select_tasks_is_deterministic_and_includes_all_multi_outputs() -> None:
    challenges = {}
    for index in range(20):
        challenges[f"single_{index:02d}"] = _task(1)
    for index in range(4):
        challenges[f"multi_{index}"] = _task(2)
    selected, active = select_tasks(
        challenges,
        challenges,
        FakeRules,
    )
    assert len(selected) == 16
    assert selected == select_tasks(
        challenges,
        challenges,
        FakeRules,
    )[0]
    assert all(f"multi_{index}" in selected for index in range(4))
    assert sum(len(indexes) for indexes in active.values()) == 20


def test_select_tasks_rejects_content_mismatch() -> None:
    challenges = {"task": _task(1)}
    mismatch = {"task": _task(2)}
    with pytest.raises(ValueError, match="mismatch"):
        select_tasks(challenges, mismatch, FakeRules)
