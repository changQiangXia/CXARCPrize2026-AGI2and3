import numpy as np

from src.arc2_anchored_consensus_selector import select_output


def _sample(grid, beam, aug):
    return {
        "solution": np.asarray(grid, dtype=int),
        "beam_score": beam,
        "score_aug": list(aug),
    }


def _base_samples():
    return {
        "task_0.primary.a.out0": _sample(
            [[1, 1], [1, 1]], beam=0.0, aug=[0.0] * 8
        ),
        "task_0.primary.b.out0": _sample(
            [[1, 1], [1, 1]], beam=0.0, aug=[0.0] * 8
        ),
        "task_0.primary.c.out0": _sample(
            [[1, 1], [1, 1]], beam=0.0, aug=[0.0] * 8
        ),
        "task_0.primary.d.out0": _sample(
            [[2, 2], [2, 2]], beam=0.0, aug=[1.0] * 8
        ),
    }


def test_anchored_rank_two_novel_adapter_is_selected() -> None:
    samples = {
        **_base_samples(),
        "task_0.adapter.p3.out0": _sample(
            [[1, 1], [1, 1]], beam=0.0, aug=[0.0] * 8
        ),
        "task_0.adapter.p3.out1": _sample(
            [[3, 3], [3, 3]], beam=0.0, aug=[1.5] * 8
        ),
    }
    selection = select_output(samples)
    assert np.array_equal(selection.attempts[0], [[1, 1], [1, 1]])
    assert np.array_equal(selection.attempts[1], [[3, 3], [3, 3]])
    assert selection.diagnostics["source"] == "anchored_adapter_diversity"
    assert selection.diagnostics["novel_adapter_rank"] == 2


def test_unanchored_adapter_is_rejected() -> None:
    samples = {
        **_base_samples(),
        "task_0.adapter.p3.out0": _sample(
            [[4, 4], [4, 4]], beam=0.0, aug=[0.0] * 8
        ),
        "task_0.adapter.p3.out1": _sample(
            [[3, 3], [3, 3]], beam=0.0, aug=[1.5] * 8
        ),
    }
    selection = select_output(samples)
    assert not selection.diagnostics["alternate_filled"]
    assert selection.diagnostics["adapter_anchor_in_primary"] is False


def test_adapter_rank_three_is_allowed_when_anchor_is_not_full_support() -> None:
    samples = {
        **_base_samples(),
        "task_0.adapter.p3.out0": _sample(
            [[1, 1], [1, 1]], beam=0.0, aug=[0.0] * 8
        ),
        "task_0.adapter.p3.out1": _sample(
            [[2, 2], [2, 2]], beam=0.0, aug=[0.5] * 8
        ),
        "task_0.adapter.p3.out2": _sample(
            [[3, 3], [3, 3]], beam=0.0, aug=[1.5] * 8
        ),
    }
    selection = select_output(samples)
    assert selection.diagnostics["alternate_filled"]
    assert selection.diagnostics["novel_adapter_rank"] == 3
    assert np.array_equal(selection.attempts[1], [[3, 3], [3, 3]])


def test_full_support_freezes_adapter_tail() -> None:
    samples = {
        "task_0.primary.a.out0": _sample(
            [[1, 1], [1, 1]], beam=0.0, aug=[0.0] * 8
        ),
        "task_0.primary.b.out0": _sample(
            [[1, 1], [1, 1]], beam=0.0, aug=[0.0] * 8
        ),
        "task_0.adapter.p3.out0": _sample(
            [[1, 1], [1, 1]], beam=0.0, aug=[0.0] * 8
        ),
        "task_0.adapter.p3.out1": _sample(
            [[3, 3], [3, 3]], beam=0.0, aug=[1.5] * 8
        ),
    }
    selection = select_output(samples)
    assert not selection.diagnostics["alternate_filled"]
    assert np.array_equal(selection.attempts[1], [[1, 1], [1, 1]])
