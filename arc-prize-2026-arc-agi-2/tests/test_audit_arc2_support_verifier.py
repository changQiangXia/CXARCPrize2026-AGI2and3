from __future__ import annotations

import numpy as np

from src.audit_arc2_cross_architecture_pool import RankedGrid, _grid_key
from src.audit_arc2_support_verifier import (
    _components,
    _select,
    build_candidates,
)


def test_components_counts_four_connected_region_sizes():
    mask = np.asarray(
        [
            [1, 1, 0, 0],
            [0, 1, 0, 1],
            [0, 0, 0, 1],
        ]
    )

    assert sorted(_components(mask)) == [2, 3]


def test_candidate_builder_includes_consensus_and_fallback():
    truth = np.asarray([[1, 1], [1, 1]])
    attempt1 = np.zeros((2, 2), dtype=int)
    attempt2 = np.full((2, 2), 2, dtype=int)
    distractor = np.full((2, 2), 3, dtype=int)
    pass_a = (
        RankedGrid(truth, 1.0),
        RankedGrid(distractor, 0.5),
    )
    pass_b = (
        RankedGrid(truth, 1.0),
        RankedGrid(distractor, 0.5),
    )

    rows = build_candidates(
        attempt1=attempt1,
        attempt2=attempt2,
        pass_a=pass_a,
        pass_b=pass_b,
        truth=truth,
    )

    assert any("fallback_attempt2" in row["rules"] for row in rows)
    assert any("supermajority_top2" in row["rules"] for row in rows)
    assert sum(row["label"] for row in rows) >= 1
    assert all("fraction_support_ge2" in row["features"] for row in rows)


def test_candidate_builder_retains_duplicate_attempt2_fallback():
    attempt = np.zeros((2, 2), dtype=int)
    truth = np.asarray([[1, 1], [1, 1]])
    rows = build_candidates(
        attempt1=attempt,
        attempt2=attempt,
        pass_a=(RankedGrid(truth, 1.0),),
        pass_b=(RankedGrid(truth, 1.0),),
        truth=truth,
    )

    assert any("fallback_attempt2" in row["rules"] for row in rows)


def test_select_falls_back_below_threshold():
    truth = np.asarray([[1, 1], [1, 1]])
    attempt2 = np.full((2, 2), 2, dtype=int)
    rows = {
        "task_0": [
            {
                "grid": truth,
                "rules": ("source",),
                "features": {},
            },
            {
                "grid": attempt2,
                "rules": ("fallback_attempt2",),
                "features": {},
            },
        ]
    }
    probabilities = {
        ("task_0", _grid_key(truth)): 0.4,
        ("task_0", _grid_key(attempt2)): 0.1,
    }

    selected = _select(
        rows,
        probabilities,
        threshold=0.5,
    )

    assert np.array_equal(selected["task_0"], attempt2)


def test_select_uses_candidate_above_threshold():
    truth = np.asarray([[1, 1], [1, 1]])
    attempt2 = np.full((2, 2), 2, dtype=int)
    rows = {
        "task_0": [
            {
                "grid": truth,
                "rules": ("source",),
                "features": {},
            },
            {
                "grid": attempt2,
                "rules": ("fallback_attempt2",),
                "features": {},
            },
        ]
    }
    probabilities = {
        ("task_0", _grid_key(truth)): 0.8,
        ("task_0", _grid_key(attempt2)): 0.1,
    }

    selected = _select(
        rows,
        probabilities,
        threshold=0.5,
    )

    assert np.array_equal(selected["task_0"], truth)
