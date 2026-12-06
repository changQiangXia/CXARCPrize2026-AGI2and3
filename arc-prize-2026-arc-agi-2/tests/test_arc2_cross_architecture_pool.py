from __future__ import annotations

from collections import Counter

import numpy as np

from src.audit_arc2_cross_architecture_pool import (
    PolicySpec,
    RankedGrid,
    SeedPool,
    _grid_key,
    select_policy,
)


def _seed_pool(*grids_and_scores: tuple[list[list[int]], float]) -> SeedPool:
    ranked = tuple(
        RankedGrid(np.asarray(grid), score)
        for grid, score in grids_and_scores
    )
    counts = Counter(_grid_key(item.grid) for item in ranked)
    return SeedPool(
        ranked=ranked,
        occurrence_counts=dict(counts),
        best_ranks={
            _grid_key(item.grid): rank
            for rank, item in enumerate(ranked, start=1)
        },
    )


def test_dual_top1_agreement_replaces_only_unique_consensus() -> None:
    base = {
        "a_0": (np.asarray([[1]]), np.asarray([[2]])),
    }
    primary = {"a_0": (RankedGrid(np.asarray([[1]]), 4.0),)}
    secondary = {"a_0": (RankedGrid(np.asarray([[2]]), 3.0),)}
    pools = {
        0: {
            "a_0": _seed_pool(
                ([[9]], 2.0),
                ([[3]], 1.0),
            )
        },
        1: {
            "a_0": _seed_pool(
                ([[9]], 1.0),
                ([[4]], 0.0),
            )
        },
    }
    spec = PolicySpec(
        "agree",
        "dual_top_k",
        source_seeds=(0, 1),
        top_k=1,
    )
    selected, decisions = select_policy(
        base,
        primary,
        secondary,
        pools,
        spec,
        frozenset(),
    )
    assert selected["a_0"][0].tolist() == [[1]]
    assert selected["a_0"][1].tolist() == [[9]]
    assert decisions[0]["status"] == "replaced_attempt_2"


def test_consensus_duplicate_of_incumbent_keeps_both_attempts() -> None:
    incumbent = np.asarray([[1]])
    replacement = np.asarray([[1]])
    base = {"a_0": (incumbent, np.asarray([[2]]))}
    primary = {"a_0": (RankedGrid(incumbent, 4.0),)}
    secondary = {"a_0": (RankedGrid(np.asarray([[2]]), 3.0),)}
    pools = {
        0: {"a_0": _seed_pool(([[1]], 2.0))},
        1: {"a_0": _seed_pool(([[1]], 1.0))},
    }
    selected, decisions = select_policy(
        base,
        primary,
        secondary,
        pools,
        PolicySpec(
            "agree",
            "dual_top_k",
            source_seeds=(0, 1),
            top_k=1,
        ),
        frozenset(),
    )
    assert np.array_equal(selected["a_0"][0], incumbent)
    assert np.array_equal(selected["a_0"][1], np.asarray([[2]]))
    assert decisions[0]["status"] == "duplicate_incumbent"


def test_protected_astra_output_is_unchanged() -> None:
    base = {
        "a_0": (np.asarray([[1]]), np.asarray([[2]])),
    }
    primary = {"a_0": (RankedGrid(np.asarray([[1]]), 4.0),)}
    secondary = {"a_0": (RankedGrid(np.asarray([[2]]), 3.0),)}
    pools = {
        0: {"a_0": _seed_pool(([[9]], 2.0))},
        1: {"a_0": _seed_pool(([[9]], 1.0))},
    }
    selected, decisions = select_policy(
        base,
        primary,
        secondary,
        pools,
        PolicySpec(
            "agree",
            "dual_top_k",
            source_seeds=(0, 1),
            top_k=1,
        ),
        frozenset({"a_0"}),
    )
    assert selected["a_0"][1].tolist() == [[2]]
    assert decisions == []


def test_directional_support_requires_target_pool_occurrence() -> None:
    base = {
        "a_0": (np.asarray([[1]]), np.asarray([[2]])),
    }
    primary = {"a_0": (RankedGrid(np.asarray([[1]]), 4.0),)}
    secondary = {"a_0": (RankedGrid(np.asarray([[2]]), 3.0),)}
    pools = {
        0: {"a_0": _seed_pool(([[9]], 2.0))},
        1: {"a_0": _seed_pool(([[8]], 1.0))},
    }
    selected, decisions = select_policy(
        base,
        primary,
        secondary,
        pools,
        PolicySpec(
            "directional",
            "directional",
            source_seeds=(0,),
            support_seed=1,
            min_occurrences=1,
        ),
        frozenset(),
    )
    assert selected["a_0"][1].tolist() == [[2]]
    assert decisions == []
