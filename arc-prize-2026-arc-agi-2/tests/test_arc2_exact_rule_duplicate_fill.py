from __future__ import annotations

from copy import deepcopy

from src.arc2_exact_rule_duplicate_fill import overlay_duplicate_attempts


class FakeRules:
    @staticmethod
    def valid_grid(grid):
        return (
            isinstance(grid, list)
            and bool(grid)
            and bool(grid[0])
            and all(len(row) == len(grid[0]) for row in grid)
            and all(type(value) is int and 0 <= value <= 9 for row in grid for value in row)
        )

    @staticmethod
    def exact_predictions(task, test_input):
        mode = task.get("mode")
        if mode == "unique":
            return {"rule_a": [[1]], "rule_b": [[1]]}
        if mode == "ambiguous":
            return {"rule_a": [[1]], "rule_b": [[2]]}
        if mode == "same":
            return {"rule_a": [[0]]}
        if mode == "error":
            raise RuntimeError("synthetic rule failure")
        return {}


def _submission():
    return {
        "duplicate": [
            {"attempt_1": [[0]], "attempt_2": [[0]]},
        ],
        "separate": [
            {"attempt_1": [[0]], "attempt_2": [[2]]},
        ],
        "ambiguous": [
            {"attempt_1": [[0]], "attempt_2": [[0]]},
        ],
        "same": [
            {"attempt_1": [[0]], "attempt_2": [[0]]},
        ],
        "error": [
            {"attempt_1": [[0]], "attempt_2": [[0]]},
        ],
    }


def test_duplicate_gate_only_fills_unambiguous_slots() -> None:
    tasks = {
        "duplicate": {"mode": "unique", "test": [{"input": [[0]]}]},
        "separate": {"mode": "unique", "test": [{"input": [[0]]}]},
        "ambiguous": {"mode": "ambiguous", "test": [{"input": [[0]]}]},
        "same": {"mode": "same", "test": [{"input": [[0]]}]},
        "error": {"mode": "error", "test": [{"input": [[0]]}]},
    }
    baseline = _submission()
    original = deepcopy(baseline)
    updated, diagnostics = overlay_duplicate_attempts(
        tasks,
        baseline,
        FakeRules,
    )

    assert baseline == original
    assert updated["duplicate"][0] == {
        "attempt_1": [[0]],
        "attempt_2": [[1]],
    }
    assert updated["separate"][0] == original["separate"][0]
    assert updated["ambiguous"][0] == original["ambiguous"][0]
    assert updated["same"][0] == original["same"][0]
    assert updated["error"][0] == original["error"][0]
    assert diagnostics["duplicate:0"]["status"] == "filled_duplicate_slot"
    assert "separate:0" not in diagnostics
    assert diagnostics["ambiguous:0"]["status"] == "ambiguous"
    assert diagnostics["same:0"]["status"] == "already_present"
    assert diagnostics["error:0"]["status"] == "error"
    for task_id in tasks:
        assert (
            updated[task_id][0]["attempt_1"]
            == original[task_id][0]["attempt_1"]
        )
