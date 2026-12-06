from __future__ import annotations

import numpy as np

from src.run_arc2_screen_confirm_support_panel import (
    PLAN_PATH,
    apply_demo_stress,
    evaluate_y_confirmation,
    select_x_tasks,
    validate_source_selection,
)
from src.audit_arc2_cross_architecture_pool import _read_json


def test_registered_source_tasks_match_public_candidate_recall_rule():
    plan = _read_json(PLAN_PATH)
    report = validate_source_selection(plan)

    assert report["eligible_tasks"] == sorted(plan["source_tasks"])
    assert len(report["eligible_outputs"]) == 8


def test_demo_stress_drops_one_and_keeps_at_least_two():
    challenges = {
        "txa": {"train": [{"input": [[1]]} for _ in range(3)]},
        "txb": {"train": [{"input": [[2]]} for _ in range(2)]},
    }
    manifest = {
        "outputs": 2,
        "manifest": [
            {"source_task": "a", "transformed_task": "txa"},
            {"source_task": "b", "transformed_task": "txb"},
        ],
    }

    stressed, report = apply_demo_stress(
        challenges,
        manifest,
        salt="fixed",
    )

    assert len(challenges["txa"]["train"]) == 3
    assert len(stressed["txa"]["train"]) == 2
    assert len(stressed["txb"]["train"]) == 2
    assert report["rows"][0]["dropped_index"] in (0, 1, 2)
    assert report["rows"][0]["remaining_train_count"] == 2
    assert report["rows"][1]["dropped_index"] is None


def test_select_x_tasks_keeps_only_recoverable_control_misses():
    truth = {
        "a_0": np.asarray([[1, 1]]),
        "b_0": np.asarray([[2, 2]]),
        "c_0": np.asarray([[3, 3]]),
    }
    wrong = np.asarray([[0, 0]])
    attempts = {
        key: (wrong.copy(), wrong.copy()) for key in truth
    }
    primary = {
        "a_0": [wrong, wrong, truth["a_0"]],
        "b_0": [wrong, wrong, wrong, wrong],
        "c_0": [wrong, wrong, wrong, wrong, truth["c_0"]],
    }
    secondary = {
        "a_0": [wrong],
        "b_0": [wrong],
        "c_0": [wrong],
    }

    selected = select_x_tasks(
        attempts,
        primary,
        secondary,
        truth,
        top_k=4,
        task_cap=1,
    )

    assert selected["qualified_outputs"] == [
        {
            "output_key": "a_0",
            "task": "a",
            "top4_a_oracle": True,
            "top4_b_oracle": False,
        }
    ]
    assert selected["selected_tasks"] == ["a"]
    assert selected["selected_outputs"] == ["a_0"]


def test_y_confirmation_advances_on_zero_loss_gain():
    truth_grid = np.asarray([[1, 1], [1, 1]])
    attempt1 = np.zeros((2, 2), dtype=int)
    attempt2 = np.full((2, 2), 2, dtype=int)
    distractor = np.full((2, 2), 3, dtype=int)
    truth = {"task_0": truth_grid}
    attempts = {"task_0": (attempt1, attempt2)}
    primary = {"task_0": [truth_grid, distractor]}
    secondary = {"task_0": [truth_grid, truth_grid]}

    result = evaluate_y_confirmation(
        attempts,
        primary,
        secondary,
        truth,
        {"task_0": 1.0},
        ["task"],
        protected=frozenset(),
    )

    assert result["recoverable"] == ["task_0"]
    assert result["rule"]["gained"] == ["task_0"]
    assert result["rule"]["lost"] == []
    assert result["rule"]["changed_outputs"] == 1
    assert result["rule"]["correct_replacements"] == 1
    assert result["decision"] == (
        "advance_to_larger_independent_panel_no_dev"
    )


def test_y_confirmation_is_inconclusive_without_top2_oracle():
    truth_grid = np.asarray([[1, 1], [1, 1]])
    attempt1 = np.zeros((2, 2), dtype=int)
    attempt2 = np.full((2, 2), 2, dtype=int)
    distractor = np.full((2, 2), 3, dtype=int)
    truth = {"task_0": truth_grid}
    attempts = {"task_0": (attempt1, attempt2)}

    result = evaluate_y_confirmation(
        attempts,
        {"task_0": [distractor, distractor]},
        {"task_0": [distractor, distractor]},
        truth,
        {"task_0": 1.0},
        ["task"],
        protected=frozenset(),
    )

    assert result["recoverable"] == []
    assert result["decision"] == (
        "inconclusive_no_seed_y_recoverable_oracle"
    )
