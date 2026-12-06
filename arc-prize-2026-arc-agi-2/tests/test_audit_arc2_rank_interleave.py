from __future__ import annotations

import numpy as np

from src.audit_arc2_rank_interleave import (
    _first_agreed,
    _first_distinct,
    _interleave,
)


def test_interleave_deduplicates_in_rank_order() -> None:
    a = np.asarray([[1]])
    b = np.asarray([[2]])
    c = np.asarray([[3]])
    assert [grid.tolist() for grid in _interleave([a, b], [a, c])] == [
        [[1]],
        [[2]],
        [[3]],
    ]


def test_first_distinct_skips_primary_attempt() -> None:
    first = np.asarray([[1]])
    second = np.asarray([[2]])
    assert np.array_equal(
        _first_distinct([first, second], first),
        second,
    )


def test_first_agreed_requires_cross_ranker_support() -> None:
    attempt1 = np.asarray([[0]])
    primary_only = np.asarray([[1]])
    agreed = np.asarray([[2]])
    assert np.array_equal(
        _first_agreed(
            [primary_only, agreed],
            [agreed],
            attempt1,
        ),
        agreed,
    )
