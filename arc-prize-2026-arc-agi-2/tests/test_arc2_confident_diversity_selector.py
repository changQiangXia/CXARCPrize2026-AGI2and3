from __future__ import annotations

from src.arc2_confident_diversity_selector import (
    select_output,
    split_passes,
)


def _sample(grid, score):
    return {
        "solution": grid,
        "score_aug": [score],
        "beam_score": score,
    }


def test_confident_primary_uses_novel_alternate() -> None:
    samples = {
        "v1.out0": _sample([[1]], 1.0),
        "v2.out0": _sample([[1]], 1.0),
        "v3.out0": _sample([[1]], 1.0),
        "v4.out0": _sample([[2]], 3.0),
        "v5.p3.out0": _sample([[3]], 1.0),
    }
    selection = select_output(samples)
    assert [grid.tolist() for grid in selection.attempts] == [[[1]], [[3]]]
    assert selection.diagnostics["alternate_filled"] is True
    assert selection.diagnostics["top1_support"] == 3
    assert selection.diagnostics["view_count"] == 4


def test_low_support_keeps_primary_second() -> None:
    samples = {
        "v1.out0": _sample([[1]], 1.0),
        "v2.out0": _sample([[2]], 1.0),
        "v3.out0": _sample([[3]], 1.0),
        "v4.out0": _sample([[4]], 1.0),
        "v5.p3.out0": _sample([[5]], 1.0),
    }
    selection = select_output(samples)
    assert [grid.tolist() for grid in selection.attempts] == [[[1]], [[2]]]
    assert selection.diagnostics["alternate_filled"] is False


def test_split_passes_recognizes_suffix() -> None:
    primary, base_secondary, adapter_secondary = split_passes(
        {
            "v1.out0": _sample([[1]], 1.0),
            "v2.p2.out0": _sample([[2]], 1.0),
            "v3.p3.out0": _sample([[3]], 1.0),
        }
    )
    assert set(primary) == {"v1.out0"}
    assert set(base_secondary) == {"v2.p2.out0"}
    assert set(adapter_secondary) == {"v3.p3.out0"}


def test_base_secondary_is_part_of_frozen_default_selection() -> None:
    samples = {
        "v1.out0": _sample([[1]], 1.0),
        "v2.out0": _sample([[2]], 1.0),
        "v3.out0": _sample([[3]], 1.0),
        "v4.out0": _sample([[4]], 1.0),
        "v5.p2.out0": _sample([[5]], 0.1),
        "v6.p3.out0": _sample([[6]], 0.1),
    }
    selection = select_output(samples)
    assert [grid.tolist() for grid in selection.attempts] == [[[5]], [[1]]]
    assert selection.diagnostics["alternate_filled"] is False

