"""Select strongly line-structured candidates without changing attempt 1."""

from __future__ import annotations

import numpy as np


def line_structure_score(grid) -> float:
    """Sum squared lengths of horizontal and vertical non-background runs."""
    value = np.asarray(grid)
    if value.ndim != 2 or not value.size:
        return 0.0
    score = 0.0
    for array in (value, value.T):
        for row in array:
            run = 0
            previous = 0
            for cell in [*row.tolist(), 0]:
                cell = int(cell)
                if cell != 0 and cell == previous:
                    run += 1
                    continue
                if previous != 0 and run >= 2:
                    score += float(run * run)
                run = int(cell != 0)
                previous = cell
    return score


def choose_line_structure_candidate(
    candidates,
    attempt_1,
    attempt_2,
    *,
    ratio: float = 2.0,
):
    first = np.asarray(attempt_1)
    second = np.asarray(attempt_2)
    baseline_score = line_structure_score(first)
    if baseline_score <= 0:
        return second, False
    unique = {}
    for candidate in candidates:
        value = np.asarray(candidate)
        if value.shape != first.shape:
            continue
        key = tuple(map(tuple, value.tolist()))
        unique[key] = value
    if not unique:
        return second, False
    best = max(unique.values(), key=line_structure_score)
    score = line_structure_score(best)
    if score < ratio * baseline_score:
        return second, False
    if np.array_equal(best, first) or np.array_equal(best, second):
        return second, False
    return best, True
