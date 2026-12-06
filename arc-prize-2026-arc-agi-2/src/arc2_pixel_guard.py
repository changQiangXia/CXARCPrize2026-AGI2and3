"""Conservative A/B quorum guard for structural ARC2 selections.

The structural selector owns both attempts.  This post-selector step may only
replace attempt 2.  A synthetic pixel repair requires ten votes across the two
independent top-six pools.  The earlier three-vote repair remains diagnostic
only.  When the high-quorum repair abstains and both passes agree on top 1, the
generated pass-A runner-up is retained as a lower-risk diversity hedge.
When top 1 disagrees, a pass-B runner-up may be used only if it is supported by
both pass-B metrics and at least three independent B views.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np

try:
    from src.arc2_structural_diversity_selector import (
        _augmentation_quality,
        _kgmon,
        _rank_grids,
        split_passes,
        view_support,
    )
except ImportError:
    from arc2_structural_diversity_selector import (  # type: ignore
        _augmentation_quality,
        _kgmon,
        _rank_grids,
        split_passes,
        view_support,
    )


def _pixel_supermajority(
    candidates: list[np.ndarray],
    attempt2: np.ndarray,
    required_votes: int,
) -> np.ndarray:
    incumbent = np.asarray(attempt2)
    grids = [
        np.asarray(candidate)
        for candidate in candidates
        if np.asarray(candidate).shape == incumbent.shape
    ]
    if len(grids) < required_votes:
        return incumbent.copy()
    result = incumbent.copy()
    for row in range(result.shape[0]):
        for column in range(result.shape[1]):
            counts = Counter(
                int(grid[row, column]) for grid in grids
            )
            current = int(result[row, column])
            maximum = max(counts.values())
            alternatives = [
                color
                for color, count in counts.items()
                if color != current and count == maximum
            ]
            if alternatives and maximum >= required_votes:
                result[row, column] = min(alternatives)
    return result


def guard_output(
    samples: dict[str, dict],
    attempt1: np.ndarray,
    attempt2: np.ndarray,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Return a guarded attempt 2 and label-free diagnostics."""

    primary, secondary, _ = split_passes(samples)
    primary_ranked = _rank_grids(primary, _kgmon)
    secondary_ranked = _rank_grids(secondary, _kgmon)
    secondary_aug_ranked = _rank_grids(
        secondary,
        _augmentation_quality,
    )
    candidates = primary_ranked[:2] + secondary_ranked[:2]
    strong_candidates = primary_ranked[:6] + secondary_ranked[:6]

    first = np.asarray(attempt1)
    fallback = np.asarray(attempt2)
    guarded = _pixel_supermajority(
        candidates,
        fallback,
        required_votes=3,
    )
    high_quorum = _pixel_supermajority(
        strong_candidates,
        fallback,
        required_votes=10,
    )
    top1_agreement = (
        bool(primary_ranked)
        and bool(secondary_ranked)
        and np.array_equal(
            primary_ranked[0],
            secondary_ranked[0],
        )
    )
    high_quorum_distinct = not (
        np.array_equal(high_quorum, first)
        or np.array_equal(high_quorum, fallback)
    )
    guarded_distinct = not (
        np.array_equal(guarded, first)
        or np.array_equal(guarded, fallback)
    )
    secondary_candidate = (
        secondary_ranked[1]
        if len(secondary_ranked) > 1
        else None
    )
    secondary_support = 0
    secondary_views = 0
    secondary_dual_metric = False
    secondary_distinct = False
    if secondary_candidate is not None:
        secondary_support, secondary_views = view_support(
            secondary,
            secondary_candidate,
        )
        secondary_dual_metric = any(
            np.array_equal(secondary_candidate, candidate)
            for candidate in secondary_aug_ranked[:2]
        )
        secondary_distinct = not (
            np.array_equal(secondary_candidate, first)
            or np.array_equal(secondary_candidate, fallback)
        )
    secondary_hedge = (
        not top1_agreement
        and secondary_dual_metric
        and secondary_support >= 3
        and secondary_distinct
    )
    fallback_runner_up = False
    if high_quorum_distinct:
        replacement = high_quorum
        source = "high_quorum"
    elif secondary_hedge:
        replacement = secondary_candidate
        source = "secondary_dual_metric_runner_up"
    elif (
        not guarded_distinct
        and len(primary_ranked) > 1
        and top1_agreement
    ):
        replacement = primary_ranked[1]
        fallback_runner_up = True
        source = "pass_a_runner_up"
    else:
        replacement = fallback.copy()
        source = "incumbent"

    changed = not (
        np.array_equal(replacement, first)
        or np.array_equal(replacement, fallback)
    )
    if not changed:
        replacement = fallback.copy()
        source = "incumbent"
    return replacement, {
        "changed": changed,
        "source": source,
        "fallback_runner_up": fallback_runner_up,
        "primary_candidates": len(primary_ranked),
        "secondary_candidates": len(secondary_ranked),
        "secondary_dual_metric": secondary_dual_metric,
        "secondary_support": secondary_support,
        "secondary_views": secondary_views,
        "top1_agreement": top1_agreement,
        "guarded_used": False,
        "guarded_changed": not np.array_equal(guarded, fallback),
        "guarded_distinct": guarded_distinct,
        "high_quorum_changed": not np.array_equal(
            high_quorum,
            fallback,
        ),
        "high_quorum_distinct": high_quorum_distinct,
        "attempt1_unchanged": True,
    }


def apply_guard(
    decoded_results: dict[str, dict[str, dict]],
    selected: dict[str, list[np.ndarray]],
) -> tuple[dict[str, list[np.ndarray]], dict[str, dict[str, Any]]]:
    """Apply the guard only to already selected output keys."""

    treated: dict[str, list[np.ndarray]] = {}
    diagnostics: dict[str, dict[str, Any]] = {}
    for output_key, attempts in selected.items():
        if not attempts:
            treated[output_key] = []
            diagnostics[output_key] = {"changed": False}
            continue
        attempt1 = np.asarray(attempts[0], dtype=int)
        attempt2 = (
            np.asarray(attempts[1], dtype=int)
            if len(attempts) > 1
            else attempt1.copy()
        )
        guarded, details = guard_output(
            decoded_results.get(output_key, {}),
            attempt1,
            attempt2,
        )
        treated[output_key] = [attempt1, guarded]
        diagnostics[output_key] = details
    return treated, diagnostics
