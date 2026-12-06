from __future__ import annotations

import numpy as np

from src.arc2_line_structure_selector import (
    choose_line_structure_candidate,
    line_structure_score,
)


def test_line_score_prefers_complete_lines() -> None:
    sparse = np.asarray([[1, 0, 1], [0, 1, 0], [1, 0, 1]])
    lines = np.asarray([[1, 1, 1], [0, 0, 0], [2, 2, 2]])
    assert line_structure_score(lines) > line_structure_score(sparse)


def test_selector_requires_two_x_structural_score() -> None:
    incumbent = np.asarray([[1, 0, 0], [1, 0, 0], [0, 0, 0]])
    original_second = np.asarray([[1, 0, 1], [1, 0, 1], [1, 0, 1]])
    structured = np.asarray([[1, 1, 1], [1, 1, 1], [1, 1, 1]])
    selected, changed = choose_line_structure_candidate(
        [incumbent, original_second, structured],
        incumbent,
        original_second,
    )
    assert changed
    assert np.array_equal(selected, structured)


def test_selector_never_changes_attempt_1_and_rejects_weak_gain() -> None:
    incumbent = np.asarray([[1, 1, 0], [0, 0, 0], [0, 0, 0]])
    weak = np.asarray([[1, 0, 0], [1, 0, 0], [0, 0, 0]])
    selected, changed = choose_line_structure_candidate(
        [incumbent, weak],
        incumbent,
        weak,
    )
    assert not changed
    assert np.array_equal(selected, weak)
