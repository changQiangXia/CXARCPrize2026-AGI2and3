from __future__ import annotations

import numpy as np

from src.audit_arc2_conditional_c_full_pool import (
    load_conditional_decoder,
    merge_selected_tail,
    select_conditional_whole_pass,
    select_support_capped_tail_tasks,
    split_passes,
)


def _sample(solution, score: float) -> dict:
    return {
        "solution": np.asarray(solution),
        "beam_score": 0.0,
        "score_aug": [1.0 - score] * 8,
    }


def test_support_capped_routing_matches_candidate_at_cap_three() -> None:
    module = load_conditional_decoder()
    decoded = {
        "a_0": {
            "a_0.view.out0": _sample([[1]], -10.0),
        },
        "b_0": {
            "b_0.view.out0": _sample([[2]], -9.0),
            "b_0.view2.out0": _sample([[2]], -8.5),
        },
        "c_0": {
            "c_0.view.out0": _sample([[3]], -8.0),
            "c_0.view2.out0": _sample([[3]], -7.5),
            "c_0.view3.out0": _sample([[3]], -7.0),
            "c_0.view4.out0": _sample([[3]], -6.5),
        },
    }
    all_tasks = ["a", "b", "c", "uncovered"]
    expected = module.select_low_support_tail_tasks(
        decoded,
        all_tasks,
        quantile=0.4,
        max_support=3,
        max_tasks=3,
    )
    actual = select_support_capped_tail_tasks(
        decoded,
        all_tasks,
        quantile=0.4,
        max_support=3,
        max_tasks=3,
        module=module,
    )
    assert actual["threshold"] == expected["threshold"]
    assert actual["selected_tasks"] == expected["tasks"]
    assert "c" not in actual["eligible_tasks"]
    assert actual["uncovered_tasks"] == ["uncovered"]
    assert actual["task_rankings"][0]["task"] == "uncovered"
    assert actual["task_rankings"][0]["score"] is None


def test_tail_budget_filters_outputs_by_task_not_sample_name() -> None:
    primary = {
        "a_0": {"a_0.view.out0": _sample([[1]], 1.0)},
        "b_0": {"b_0.view.out0": _sample([[2]], 1.0)},
    }
    tail = {
        "a_0": {"a_0.tail.p3.out0": _sample([[3]], 2.0)},
        "b_0": {"b_0.tail.p3.out0": _sample([[4]], 2.0)},
    }
    merged = merge_selected_tail(primary, tail, {"a"})
    assert set(merged) == {"a_0", "b_0"}
    assert set(merged["a_0"]) == {"a_0.view.out0", "a_0.tail.p3.out0"}
    assert set(merged["b_0"]) == {"b_0.view.out0"}
    primary_only, tail_only = split_passes(merged, ".p3")
    assert set(primary_only) == {"a_0", "b_0"}
    assert set(tail_only) == {"a_0"}


def test_whole_pass_switch_respects_support_cap_and_task_budget() -> None:
    module = load_conditional_decoder()
    decoded = {
        "a_0": {
            "a_0.view.out0": _sample([[1]], -10.0),
            "a_0.tail.p3.out0": _sample([[9]], -2.0),
        },
        "b_0": {
            "b_0.view.out0": _sample([[2]], -9.0),
            "b_0.view2.out0": _sample([[2]], -8.5),
            "b_0.tail.p3.out0": _sample([[8]], -1.0),
        },
    }
    selection, switched = select_conditional_whole_pass(
        decoded,
        {"a"},
        quantile=1.0,
        max_support=1,
        module=module,
    )
    assert [grid.tolist() for grid in selection["a_0"]] == [[[9]], [[1]]]
    assert [grid.tolist() for grid in selection["b_0"]] == [[[2]]]
    assert switched == ["a_0"]
