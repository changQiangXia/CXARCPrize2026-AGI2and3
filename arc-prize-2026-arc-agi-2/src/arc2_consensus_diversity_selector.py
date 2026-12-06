"""Consensus-gated second attempt plus confident adapter diversity.

The primary attempt is always the KGMon top-1.  When KGMon and the
full-probmul selector agree on top-1, the normal KGMon second attempt is kept
and the adapter tail may replace it under the existing confident-novelty
gate.  When the selectors disagree, the second attempt comes from the
full-probmul ordering, which is the zero-parameter hedge validated on the
frozen public panels.
"""

from __future__ import annotations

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
        elif ".p2" in source:
            base_secondary[sample_id] = sample
        else:
            primary[sample_id] = sample
    return primary, base_secondary, adapter_secondary


@dataclass(frozen=True, slots=True)
class Selection:
    attempts: tuple[np.ndarray, ...]
    diagnostics: dict[str, Any]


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
    if agree:
        attempt2 = next(
            (
                grid
                for grid in base_kg[1:]
                if not np.array_equal(grid, attempt1)
            ),
            None,
        )
        source = "kgmon_agreement"
    else:
        attempt2 = next(
            (
                grid
                for grid in base_pm
                if not np.array_equal(grid, attempt1)
            ),
            None,
        )
        source = "probmul_disagreement"

    support, views = view_support(base_samples, attempt1)
    diagnostics: dict[str, Any] = {
        "source": source,
        "selector_agreement": agree,
        "top1_support": support,
        "view_count": views,
        "alternate_filled": False,
    }

    # Keep the disagreement hedge intact.  Only the agreement branch spends
    # the second slot on an adapter candidate absent from the base pool.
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

    if attempt2 is None:
        attempt2 = attempt1
    return Selection(
        (attempt1, attempt2),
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
