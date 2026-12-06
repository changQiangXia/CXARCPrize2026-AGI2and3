"""Structural-diversity attempt-2 selection with an anchored adapter hedge.

The primary attempt is always the base KGMon top-1.  On a KGMon/probmul
top-1 disagreement, the first distinct probmul candidate keeps the existing
hedge.  On agreement, the second attempt is the more structurally distinct of
the KGMon and probmul runners-up.  A high-support adapter branch may replace
that attempt-2 choice only with a candidate absent from the complete base pool.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any, Iterable

import numpy as np


def _hash(grid: np.ndarray) -> tuple[tuple[int, ...], ...]:
    return tuple(tuple(int(value) for value in row) for row in np.asarray(grid))


def _kgmon(guesses: Iterable[dict]) -> float:
    values = list(guesses)
    if not values:
        return 0.0
    return len(values) - float(
        np.mean(
            [
                np.mean(guess["score_aug"])
                for guess in values
            ]
        )
    )


def _probmul(guesses: Iterable[dict], baseline: float = 3.0) -> float:
    values = list(guesses)
    if not values:
        return 0.0
    beam = float(
        np.sum([baseline - guess["beam_score"] for guess in values])
    )
    augmented = float(
        np.mean(
            [
                np.sum([baseline - score for score in guess["score_aug"]])
                for guess in values
            ]
        )
    )
    return beam + augmented


def _augmentation_quality(guesses: Iterable[dict]) -> float:
    values = list(guesses)
    if not values:
        return 0.0
    return -float(
        np.mean(
            [
                np.mean(guess["score_aug"])
                for guess in values
            ]
        )
    )


def _rank_grids(samples: dict[str, dict], scorer) -> list[np.ndarray]:
    grouped: dict[tuple, list[dict]] = {}
    for sample in samples.values():
        grid = np.asarray(sample["solution"], dtype=int)
        grouped.setdefault(_hash(grid), []).append(sample)
    ordered = sorted(
        grouped.items(),
        key=lambda item: -scorer(item[1]),
    )
    return [
        np.asarray(guesses[0]["solution"], dtype=int)
        for _, guesses in ordered
    ]


def _consensus3_choice(
    primary: dict[str, dict],
    secondary: dict[str, dict],
    attempt1: np.ndarray,
    attempt2: np.ndarray,
    min_appearance: int = 3,
) -> tuple[np.ndarray | None, dict[str, Any]]:
    appearances: Counter[tuple] = Counter()
    borda: Counter[tuple] = Counter()
    best_rank: dict[tuple, int] = {}
    grids: dict[tuple, np.ndarray] = {}
    pass_top2: dict[tuple, set[int]] = {}
    for pass_index, pass_samples in enumerate((primary, secondary)):
        for scorer in (_kgmon, _augmentation_quality):
            ranked = _rank_grids(pass_samples, scorer)
            for rank, grid in enumerate(ranked, start=1):
                key = _hash(grid)
                appearances[key] += int(rank <= 2)
                if rank <= 2:
                    pass_top2.setdefault(key, set()).add(pass_index)
                borda[key] += max(0, 3 - rank)
                best_rank[key] = min(best_rank.get(key, 999), rank)
                grids[key] = grid
    first_hash = _hash(attempt1)
    second_hash = _hash(attempt2)
    ordered = sorted(
        grids,
        key=lambda key: (
            appearances[key],
            borda[key],
            -best_rank[key],
            key,
        ),
        reverse=True,
    )
    choice = next(
        (
            grids[key]
            for key in ordered
            if appearances[key] >= min_appearance
            and best_rank[key] == 1
            and pass_top2.get(key) == {0, 1}
            and key not in (first_hash, second_hash)
            and grids[key].shape == attempt2.shape
        ),
        None,
    )
    if choice is None:
        return None, {
            "appearance": 0,
            "borda": 0,
            "best_rank": None,
        }
    key = _hash(choice)
    return choice, {
        "appearance": appearances[key],
        "borda": borda[key],
        "best_rank": best_rank[key],
    }


def _different(left: np.ndarray, right: np.ndarray) -> bool:
    return not np.array_equal(np.asarray(left), np.asarray(right))


def _difference_ratio(left: np.ndarray, right: np.ndarray) -> float:
    left = np.asarray(left)
    right = np.asarray(right)
    if left.shape != right.shape:
        return 1.0
    if left.size == 0:
        return 0.0
    return float(np.count_nonzero(left != right)) / float(left.size)


def view_support(
    samples: dict[str, dict],
    grid: np.ndarray,
) -> tuple[int, int]:
    target = _hash(grid)
    support_views = set()
    all_views = set()
    for sample_id, sample in samples.items():
        view_id = sample_id.rsplit(".out", 1)[0]
        all_views.add(view_id)
        if _hash(np.asarray(sample["solution"], dtype=int)) == target:
            support_views.add(view_id)
    return len(support_views), len(all_views)


def split_passes(
    samples: dict[str, dict],
) -> tuple[dict[str, dict], dict[str, dict], dict[str, dict]]:
    primary = {}
    base_secondary = {}
    adapter_secondary = {}
    for sample_id, sample in samples.items():
        source = sample_id.split(".out", 1)[0]
        if ".p3" in source:
            adapter_secondary[sample_id] = sample
        elif ".p2" in source or ".b" in source or ".second" in source:
            base_secondary[sample_id] = sample
        else:
            primary[sample_id] = sample
    return primary, base_secondary, adapter_secondary


@dataclass(frozen=True, slots=True)
class Selection:
    attempts: tuple[np.ndarray, ...]
    diagnostics: dict[str, Any]


def _first_different(
    candidates: list[np.ndarray],
    reference: np.ndarray,
) -> np.ndarray | None:
    return next(
        (
            candidate
            for candidate in candidates
            if _different(candidate, reference)
        ),
        None,
    )


def select_output(samples: dict[str, dict]) -> Selection:
    primary, base_secondary, adapter_secondary = split_passes(samples)
    base_samples = {**primary, **base_secondary}
    base_kg = _rank_grids(base_samples, _kgmon)
    base_pm = _rank_grids(base_samples, _probmul)
    adapter_ranked = _rank_grids(adapter_secondary, _kgmon)
    if not base_kg and not adapter_ranked:
        return Selection((), {"source": "empty"})
    if not base_kg:
        return Selection(tuple(adapter_ranked[:2]), {"source": "alternate_only"})

    attempt1 = base_kg[0]
    agree = bool(base_pm) and np.array_equal(attempt1, base_pm[0])
    kg_second = _first_different(base_kg[1:], attempt1)
    pm_second = _first_different(base_pm[:2], attempt1)

    kg_difference = (
        _difference_ratio(kg_second, attempt1)
        if kg_second is not None
        else -1.0
    )
    pm_difference = (
        _difference_ratio(pm_second, attempt1)
        if pm_second is not None
        else -1.0
    )

    attempt2: np.ndarray | None
    if not agree and pm_second is not None:
        attempt2 = pm_second
        source = "probmul_disagreement"
        structural_tie = "probmul"
    elif agree and pm_second is not None and kg_second is not None:
        if pm_difference > kg_difference:
            attempt2 = pm_second
            structural_tie = "probmul"
        else:
            attempt2 = kg_second
            structural_tie = "kgmon"
        source = "structural_max_agreement"
    elif pm_second is not None:
        attempt2 = pm_second
        source = "probmul_only"
        structural_tie = "probmul"
    elif kg_second is not None:
        attempt2 = kg_second
        source = "kgmon_only"
        structural_tie = "kgmon"
    else:
        attempt2 = None
        source = "single_candidate"
        structural_tie = "none"

    if attempt2 is None:
        attempt2 = next(
            (
                candidate
                for candidate in base_kg[1:8]
                if _difference_ratio(candidate, attempt1) > 0.25
            ),
            None,
        )
    if attempt2 is None:
        attempt2 = kg_second
    if attempt2 is None:
        attempt2 = attempt1.copy()

    support, views = view_support(base_samples, attempt1)
    diagnostics: dict[str, Any] = {
        "source": source,
        "selector_agreement": agree,
        "top1_support": support,
        "view_count": views,
        "alternate_filled": False,
        "structural_tie": structural_tie,
        "kgmon_second_difference": round(kg_difference, 6),
        "probmul_second_difference": round(pm_difference, 6),
    }

    consensus_choice, consensus_diagnostics = _consensus3_choice(
        primary,
        base_secondary,
        attempt1,
        attempt2,
    )
    diagnostics["consensus3"] = consensus_diagnostics
    if consensus_choice is not None:
        attempt2 = consensus_choice
        diagnostics["source"] = "consensus3_stacked"

    if agree and views and support / views >= 0.75:
        control_hashes = {_hash(grid) for grid in base_kg}
        shapes = {attempt1.shape}
        if attempt2 is not None:
            shapes.add(attempt2.shape)
        replacement = next(
            (
                grid
                for grid in adapter_ranked
                if _hash(grid) not in control_hashes
                and grid.shape in shapes
                and not np.array_equal(grid, attempt1)
                and (
                    attempt2 is None
                    or not np.array_equal(grid, attempt2)
                )
            ),
            None,
        )
        if replacement is not None:
            attempt2 = replacement
            diagnostics["source"] = "adapter_diversity"
            diagnostics["alternate_filled"] = True

    return Selection(
        (attempt1, np.asarray(attempt2, dtype=int)),
        diagnostics,
    )


def select_all(
    decoded_results: dict[str, dict[str, dict]],
) -> tuple[dict[str, list[np.ndarray]], dict[str, dict[str, Any]]]:
    selected = {}
    diagnostics = {}
    for output_key, samples in decoded_results.items():
        selection = select_output(samples)
        selected[output_key] = [np.asarray(grid) for grid in selection.attempts]
        diagnostics[output_key] = selection.diagnostics
    return selected, diagnostics
