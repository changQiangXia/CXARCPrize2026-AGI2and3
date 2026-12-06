"""Consensus-gated attempt-2 selection with an anchored adapter tail."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

import numpy as np


MAX_NOVEL_RANK = 3


def _hash(grid: np.ndarray) -> tuple[tuple[int, ...], ...]:
    return tuple(tuple(int(value) for value in row) for row in np.asarray(grid))


def _kgmon(guesses: Iterable[dict]) -> float:
    values = list(guesses)
    if not values:
        return 0.0
    return len(values) - float(
        np.mean([np.mean(guess["score_aug"]) for guess in values])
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
    ordered = sorted(grouped.items(), key=lambda item: -scorer(item[1]))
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
    primary: dict[str, dict] = {}
    base_secondary: dict[str, dict] = {}
    adapter_secondary: dict[str, dict] = {}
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
    primary_kg = _rank_grids(primary, _kgmon)
    adapter_ranked = _rank_grids(adapter_secondary, _kgmon)

    if not base_kg and not adapter_ranked:
        return Selection((), {"source": "empty"})
    if not base_kg:
        return Selection(
            tuple(adapter_ranked[:2]),
            {
                "source": "alternate_only",
                "adapter_anchor_in_primary": False,
            },
        )

    # The finalizer pins attempt 1 to the primary pass.  Select the second
    # attempt from that same anchor so a pooled-base top-1 cannot silently
    # reinterpret the adapter gate after the pin.
    attempt1 = primary_kg[0] if primary_kg else base_kg[0]
    primary_is_base_top = bool(base_kg) and np.array_equal(attempt1, base_kg[0])
    agree = (
        primary_is_base_top
        and bool(base_pm)
        and np.array_equal(attempt1, base_pm[0])
    )
    if agree:
        candidates = list(primary_kg[1:]) + list(base_kg[1:])
        attempt2 = next(
            (
                grid
                for grid in candidates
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
    adapter_anchor = bool(
        adapter_ranked
        and np.array_equal(adapter_ranked[0], attempt1)
    )
    diagnostics: dict[str, Any] = {
        "source": source,
        "selector_agreement": agree,
        "top1_support": support,
        "view_count": views,
        "alternate_filled": False,
        "adapter_anchor_in_primary": adapter_anchor,
    }

    # Only an anchored adapter may spend attempt 2. Rank 2 may promote an
    # existing lower-ranked base candidate; rank 3 must be fully novel.
    if (
        agree
        and adapter_anchor
        and views
        and support / views >= 0.75
        and support < views
    ):
        # A lower-ranked base candidate is not an occupied attempt slot.  If
        # the adapter independently promotes it to rank 2, it can be a
        # legitimate recovery rather than a redundant diversity hedge.  Rank 3
        # remains stricter: it must be absent from the complete base pool.
        incumbent_hashes = {_hash(attempt1)}
        if attempt2 is not None:
            incumbent_hashes.add(_hash(attempt2))
        full_base_hashes = {_hash(grid) for grid in base_kg}
        shapes = {attempt1.shape}
        if attempt2 is not None:
            shapes.add(attempt2.shape)
        replacement = None
        replacement_rank = None
        for rank, grid in enumerate(adapter_ranked[1:], start=2):
            if rank > MAX_NOVEL_RANK:
                break
            blocked_hashes = (
                incumbent_hashes if rank == 2 else full_base_hashes
            )
            support_count = sum(
                _hash(np.asarray(sample["solution"], dtype=int))
                == _hash(grid)
                for sample in adapter_secondary.values()
            )
            if (
                _hash(grid) not in blocked_hashes
                and grid.shape in shapes
                and not np.array_equal(grid, attempt1)
                and (
                    attempt2 is None
                    or not np.array_equal(grid, attempt2)
                )
            ):
                replacement = grid
                replacement_rank = rank
                break
        if replacement is not None:
            attempt2 = replacement
            diagnostics["source"] = "anchored_adapter_diversity"
            diagnostics["alternate_filled"] = True
            diagnostics["novel_adapter_rank"] = replacement_rank
            diagnostics["novel_adapter_support"] = support_count

    if attempt2 is None:
        attempt2 = attempt1
    return Selection((attempt1, attempt2), diagnostics)


def select_all(
    decoded_results: dict[str, dict[str, dict]],
) -> tuple[dict[str, list[np.ndarray]], dict[str, dict[str, Any]]]:
    selected = {}
    diagnostics = {}
    for output_key, samples in decoded_results.items():
        selection = select_output(samples)
        selected[output_key] = [
            np.asarray(grid) for grid in selection.attempts
        ]
        diagnostics[output_key] = selection.diagnostics
    return selected, diagnostics
