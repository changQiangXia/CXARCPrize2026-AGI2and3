from __future__ import annotations

from src.arc2_exact_rule_attempt2_overlay import overlay_unique_rules


class FakeRules:
    @staticmethod
    def exact_predictions(task, test_input):
        return task["predictions"]

    @staticmethod
    def valid_grid(grid):
        return isinstance(grid, list) and bool(grid)


def test_aggressive_overlay_replaces_only_attempt2() -> None:
    tasks = {
        "unique": {
            "predictions": {"a": [[1]], "b": [[1]]},
            "test": [{"input": [[0]]}],
        },
        "ambiguous": {
            "predictions": {"a": [[1]], "b": [[2]]},
            "test": [{"input": [[0]]}],
        },
        "same": {
            "predictions": {"a": [[0]]},
            "test": [{"input": [[0]]}],
        },
    }
    submission = {
        task: [{"attempt_1": [[0]], "attempt_2": [[3]]}]
        for task in tasks
    }
    updated, diagnostics = overlay_unique_rules(
        tasks,
        submission,
        FakeRules,
    )
    assert updated["unique"][0]["attempt_1"] == [[0]]
    assert updated["unique"][0]["attempt_2"] == [[1]]
    assert updated["ambiguous"][0]["attempt_2"] == [[3]]
    assert updated["same"][0]["attempt_2"] == [[3]]
    assert diagnostics["unique:0"]["status"] == "attempt2_replaced"
    assert diagnostics["ambiguous:0"]["status"] == "ambiguous"
    assert diagnostics["same:0"]["status"] == "already_attempt_1"
