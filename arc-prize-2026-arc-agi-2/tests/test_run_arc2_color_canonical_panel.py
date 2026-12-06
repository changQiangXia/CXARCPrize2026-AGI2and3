from __future__ import annotations

from src.run_arc2_color_canonical_panel import (
    DEFAULT_TASKS,
    _safe_merge,
    _score,
)


def _row(grid: list[list[int]]) -> dict:
    return {"attempt_1": grid, "attempt_2": grid}


def test_safe_merge_only_changes_duplicate_attempts() -> None:
    base = {
        "a": [_row([[1]])],
        "b": [{"attempt_1": [[1]], "attempt_2": [[2]]}],
    }
    canonical = {
        "a": [{"attempt_1": [[3]], "attempt_2": [[4]]}],
        "b": [{"attempt_1": [[3]], "attempt_2": [[4]]}],
    }
    merged, activated = _safe_merge(base, canonical, ["a", "b"], {"a_0"})
    assert activated == ["a_0"]
    assert merged["a"][0] == {"attempt_1": [[1]], "attempt_2": [[3]]}
    assert merged["b"][0] == {"attempt_1": [[1]], "attempt_2": [[2]]}


def test_safe_merge_can_never_lose_an_exact_duplicate_solution() -> None:
    base = {"a": [_row([[1]])]}
    canonical = {"a": [_row([[2]])]}
    merged, _ = _safe_merge(base, canonical, ["a"], {"a_0"})
    assert _score(merged, {"a": [[[1]]]})[0] == 100.0


def test_safe_merge_skips_output_without_generated_candidate() -> None:
    base = {"a": [_row([[1]])]}
    canonical = {"a": [_row([[2]])]}
    merged, activated = _safe_merge(base, canonical, ["a"], set())
    assert merged == base
    assert activated == []


def test_default_panel_is_unique() -> None:
    assert DEFAULT_TASKS
    assert len(DEFAULT_TASKS) == len(set(DEFAULT_TASKS))
