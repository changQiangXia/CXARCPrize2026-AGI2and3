import numpy as np

from src.replay_arc2_lux_structural_panel import _force_pass_a_anchor


def test_force_pass_a_anchor_keeps_distinct_pooled_second() -> None:
    a1 = np.asarray([[1]])
    a2 = np.asarray([[2]])
    b1 = np.asarray([[3]])
    b2 = np.asarray([[4]])
    selected = _force_pass_a_anchor(
        {"task_0": [a1, a2]},
        {"task_0": [b1, b2]},
    )
    assert np.array_equal(selected["task_0"][0], a1)
    assert np.array_equal(selected["task_0"][1], b1)


def test_force_pass_a_anchor_uses_pass_a_second_when_pooled_duplicates() -> None:
    a1 = np.asarray([[1]])
    a2 = np.asarray([[2]])
    selected = _force_pass_a_anchor(
        {"task_0": [a1, a2]},
        {"task_0": [a1, a1]},
    )
    assert np.array_equal(selected["task_0"][0], a1)
    assert np.array_equal(selected["task_0"][1], a2)
