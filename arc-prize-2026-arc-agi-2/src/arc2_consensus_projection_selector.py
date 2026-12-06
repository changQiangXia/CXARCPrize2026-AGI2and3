"""Project a pixel consensus back onto real ARC2 candidate grids.

Pixel-majority repair can synthesize a grid that no generator produced. This
selector instead computes the frozen three-of-four consensus and returns the
closest exact candidate from the union of Pass A and Pass B top-four pools.
Only ``attempt_2`` is eligible for replacement.
"""

from __future__ import annotations

from collections import Counter

import numpy as np


def _shape(grid: np.ndarray) -> tuple[int, int]:
    value = np.asarray(grid)
    if value.ndim != 2 or value.size == 0:
        raise ValueError("ARC grid must be a non-empty matrix")
    return value.shape


def _unique(grids: list[np.ndarray]) -> list[np.ndarray]:
    result = []
    seen = set()
    for grid in grids:
        value = np.asarray(grid)
        key = (value.shape, value.tobytes())
        if key not in seen:
            seen.add(key)
            result.append(value)
    return result


def supermajority_consensus(
    top_two: list[np.ndarray],
    attempt2: np.ndarray,
    *,
    required_votes: int = 3,
) -> np.ndarray:
    """Return the frozen A/B top-two supermajority repair."""
    incumbent = np.asarray(attempt2)
    grids = [
        np.asarray(grid)
        for grid in top_two
        if _shape(grid) == _shape(incumbent)
    ]
    if len(grids) < required_votes:
        return incumbent.copy()
    result = incumbent.copy()
    for row in range(result.shape[0]):
        for column in range(result.shape[1]):
            counts = Counter(int(grid[row, column]) for grid in grids)
            current = int(incumbent[row, column])
            maximum = max(counts.values())
            alternatives = [
                color
                for color, count in counts.items()
                if color != current and count == maximum
            ]
            if alternatives and maximum >= required_votes:
                result[row, column] = min(alternatives)
    return result


def project_consensus_to_candidate(
    *,
    pass_a: list[np.ndarray],
    pass_b: list[np.ndarray],
    attempt1: np.ndarray,
    attempt2: np.ndarray,
    required_votes: int = 3,
) -> tuple[np.ndarray, dict]:
    """Select the real candidate nearest to the frozen pixel consensus."""
    attempt1 = np.asarray(attempt1)
    attempt2 = np.asarray(attempt2)
    pass_a = [np.asarray(grid) for grid in pass_a]
    pass_b = [np.asarray(grid) for grid in pass_b]
    top_two = pass_a[:2] + pass_b[:2]
    top_four = _unique(pass_a[:4] + pass_b[:4])
    consensus = supermajority_consensus(
        top_two,
        attempt2,
        required_votes=required_votes,
    )
    candidates = [
        grid
        for grid in top_four
        if grid.shape == attempt2.shape
        and not np.array_equal(grid, attempt1)
        and not np.array_equal(grid, attempt2)
    ]
    details = {
        "consensus_changed": not np.array_equal(consensus, attempt2),
        "candidate_count": len(candidates),
        "selected": False,
        "selected_hamming": None,
        "consensus_hamming_to_attempt2": float(
            np.mean(consensus != attempt2)
        ),
    }
    if not details["consensus_changed"] or not candidates:
        return attempt2, details

    def rank_key(grid: np.ndarray) -> tuple[float, int, float, tuple]:
        ranks = []
        for ranked in (pass_a, pass_b):
            for rank, candidate in enumerate(ranked, start=1):
                if np.array_equal(candidate, grid):
                    ranks.append(rank)
                    break
        distance = float(np.mean(grid != consensus))
        return (
            distance,
            min(ranks) if ranks else 10**6,
            sum(ranks) if ranks else 10**6,
            (grid.shape, grid.tobytes()),
        )

    selected = min(candidates, key=rank_key)
    details.update(
        {
            "selected": True,
            "selected_hamming": float(np.mean(selected != consensus)),
        }
    )
    return selected, details
