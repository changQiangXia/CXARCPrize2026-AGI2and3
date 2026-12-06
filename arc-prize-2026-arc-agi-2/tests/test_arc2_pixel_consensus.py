from __future__ import annotations

import numpy as np

from src.audit_arc2_pixel_consensus import (
    pixel_consensus,
    pixel_supermajority,
)


def test_pixel_consensus_majority_and_incumbent_tie_break() -> None:
    attempt2 = np.asarray([[1, 1], [1, 1]])
    candidates = [
        np.asarray([[2, 1], [1, 1]]),
        np.asarray([[2, 1], [1, 1]]),
    ]
    result = pixel_consensus(
        candidates,
        attempt2,
        include_attempt2=False,
        weighted=False,
    )
    assert result.tolist() == [[2, 1], [1, 1]]


def test_pixel_consensus_ignores_shape_mismatch() -> None:
    attempt2 = np.asarray([[1, 1]])
    result = pixel_consensus(
        [np.asarray([[2], [2]])],
        attempt2,
        include_attempt2=False,
        weighted=False,
    )
    assert np.array_equal(result, attempt2)


def test_pixel_consensus_can_include_incumbent_as_prior() -> None:
    attempt2 = np.asarray([[1, 1]])
    result = pixel_consensus(
        [np.asarray([[2, 2]])],
        attempt2,
        include_attempt2=True,
        weighted=False,
    )
    assert result.tolist() == [[1, 1]]


def test_pixel_supermajority_requires_requested_votes() -> None:
    attempt2 = np.asarray([[1, 1]])
    candidates = [
        np.asarray([[2, 1]]),
        np.asarray([[2, 1]]),
        np.asarray([[1, 1]]),
        np.asarray([[1, 1]]),
    ]
    three_votes = pixel_supermajority(
        candidates,
        attempt2,
        required_votes=3,
    )
    assert three_votes.tolist() == [[1, 1]]


def test_pixel_supermajority_changes_with_three_alternatives() -> None:
    attempt2 = np.asarray([[1]])
    result = pixel_supermajority(
        [
            np.asarray([[2]]),
            np.asarray([[2]]),
            np.asarray([[2]]),
            np.asarray([[1]]),
        ],
        attempt2,
        required_votes=3,
    )
    assert result.tolist() == [[2]]
