from __future__ import annotations

from src.audit_arc2_exact_rule_test_panel import (
    _aggressive_overlay,
    _unique_rule_grid,
)


class FakeRules:
    @staticmethod
    def exact_predictions(task, test_input):
        return {"rule_a": [[1]], "rule_b": [[1]]}

    @staticmethod
    def valid_grid(grid):
        return isinstance(grid, list) and bool(grid)


def test_unique_rule_grid_requires_one_group() -> None:
    task = {"test": [{"input": [[0]]}]}
    grid, predictions = _unique_rule_grid(
        FakeRules,
        task,
        [[0]],
    )
    assert grid == [[1]]
    assert len(predictions) == 2


def test_aggressive_overlay_changes_only_attempt2() -> None:
    challenges = {"task": {"test": [{"input": [[0]]}]}}
    submission = {
        "task": [
            {
                "attempt_1": [[0]],
                "attempt_2": [[2]],
            }
        ]
    }
    updated, diagnostics = _aggressive_overlay(
        challenges,
        submission,
        FakeRules,
    )
    assert updated["task"][0]["attempt_1"] == [[0]]
    assert updated["task"][0]["attempt_2"] == [[1]]
    assert diagnostics["task:0"]["status"] == "attempt2_replaced"
