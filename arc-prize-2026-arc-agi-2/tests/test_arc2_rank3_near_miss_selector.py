"""Tests for the rank-3 cross-pool near-miss selector."""

from __future__ import annotations

from src.arc2_rank3_near_miss_selector import overlay_rank3_near_miss


def _sample(grid, score):
    return {"solution": grid, "score_aug": [score], "beam_score": score}


def test_selects_only_close_cross_pool_rank3_candidate() -> None:
    baseline = {
        "aaaaaaaa": [
            {"attempt_1": [[1, 1], [1, 1]], "attempt_2": [[2, 2], [2, 2]]}
        ]
    }
    control = {
        "aaaaaaaa_0": {
            "a.out0": _sample([[1, 1], [1, 1]], 0.01),
            "a.out1": _sample([[2, 2], [2, 2]], 0.02),
            "a.out2": _sample([[1, 1], [1, 0]], 0.03),
        }
    }
    adapter = {
        "aaaaaaaa_0": {
            "b.p3.out0": _sample([[1, 1], [1, 1]], 0.01),
            "b.p3.out1": _sample([[2, 2], [2, 2]], 0.02),
            "b.p3.out2": _sample([[1, 1], [1, 0]], 0.03),
            "b.p3.out3": _sample([[3, 3], [3, 3]], 0.04),
        }
    }
    treated, diagnostics = overlay_rank3_near_miss(
        control_samples=control,
        adapter_samples=adapter,
        baseline_submission=baseline,
        min_base_support=1,
        min_adapter_support=1,
        max_attempt1_hamming=0.3,
    )
    assert diagnostics["aaaaaaaa_0"]["selected"] is True
    assert treated["aaaaaaaa"][0]["attempt_1"] == [[1, 1], [1, 1]]
    assert treated["aaaaaaaa"][0]["attempt_2"] == [[1, 1], [1, 0]]


def test_does_not_select_rank3_candidate_with_shape_change() -> None:
    baseline = {
        "aaaaaaaa": [
            {"attempt_1": [[1, 1], [1, 1]], "attempt_2": [[2, 2], [2, 2]]}
        ]
    }
    control = {
        "aaaaaaaa_0": {
            "a.out0": _sample([[1, 1], [1, 1]], 0.01),
            "a.out1": _sample([[2, 2], [2, 2]], 0.02),
            "a.out2": _sample([[1, 1, 1], [1, 1, 1]], 0.03),
        }
    }
    adapter = {
        "aaaaaaaa_0": {
            "b.p3.out0": _sample([[1, 1], [1, 1]], 0.01),
            "b.p3.out1": _sample([[2, 2], [2, 2]], 0.02),
            "b.p3.out2": _sample([[1, 1, 1], [1, 1, 1]], 0.03),
            "b.p3.out3": _sample([[3, 3], [3, 3]], 0.04),
        }
    }
    treated, diagnostics = overlay_rank3_near_miss(
        control_samples=control,
        adapter_samples=adapter,
        baseline_submission=baseline,
        min_base_support=1,
        min_adapter_support=1,
        max_attempt1_hamming=0.3,
    )
    assert diagnostics["aaaaaaaa_0"]["selected"] is False
    assert treated == baseline
