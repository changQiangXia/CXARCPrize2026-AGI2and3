from __future__ import annotations

import numpy as np

from src.run_arc2_transformed_support_panel import (
    _candidate_contains,
    transform_grid,
)


def test_transform_grid_preserves_rectangular_validity_and_palette() -> None:
    grid = [
        [0, 1, 2, 3],
        [4, 5, 6, 7],
        [8, 9, 0, 1],
    ]
    color_map = [3, 1, 7, 9, 0, 2, 8, 4, 6, 5]
    transformed = np.asarray(
        transform_grid(
            grid,
            rotation=1,
            transpose=True,
            color_map=color_map,
        )
    )
    assert transformed.shape == (3, 4)
    assert set(transformed.ravel().tolist()) == {
        color_map[value] for value in range(10)
    }


def test_candidate_contains_exact_grid() -> None:
    target = np.asarray([[1, 2], [3, 4]])
    samples = {
        "a": {"solution": np.asarray([[0]])},
        "b": {"solution": target},
    }
    assert _candidate_contains(samples, target)
    assert not _candidate_contains(samples, np.asarray([[4, 3], [2, 1]]))
