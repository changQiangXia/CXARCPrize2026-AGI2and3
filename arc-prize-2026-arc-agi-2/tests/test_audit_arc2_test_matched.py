from __future__ import annotations

import numpy as np

from src.audit_arc2_test_matched import _dual_pass_selector


class _Candidate:
    def __init__(self, grid: list[list[int]], score: float) -> None:
        self.grid = np.asarray(grid, dtype=int)
        self.score = score


def test_dual_pass_selector_keeps_attempt1_and_uses_supported_candidate() -> None:
    base = {"a_0": (np.asarray([[0]]), np.asarray([[0]]))}
    primary = {
        "a_0": (
            _Candidate([[1]], 0.0),
            _Candidate([[2]], -1.0),
            _Candidate([[3]], -2.0),
        )
    }
    secondary = {"a_0": (_Candidate([[3]], 0.0),)}
    selected = _dual_pass_selector(base, primary, secondary, frozenset())
    assert np.array_equal(selected["a_0"][0], np.asarray([[0]]))
    assert np.array_equal(selected["a_0"][1], np.asarray([[3]]))


def test_dual_pass_selector_does_not_change_unsupported_output() -> None:
    base = {"a_0": (np.asarray([[0]]), np.asarray([[1]]))}
    primary = {"a_0": (_Candidate([[2]], 0.0),)}
    secondary = {"a_0": (_Candidate([[3]], 0.0),)}
    selected = _dual_pass_selector(base, primary, secondary, frozenset())
    assert selected == base
