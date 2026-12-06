"""Zero-parameter consensus between KGMon and augmentation-NLL rankings."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Callable

import numpy as np


def _hashable(grid: np.ndarray) -> tuple:
    return tuple(map(tuple, np.asarray(grid)))


def _groups(samples: dict) -> dict[tuple, list[dict]]:
    grouped = defaultdict(list)
    for sample in samples.values():
        grouped[_hashable(sample["solution"])].append(sample)
    return grouped


def _kgmon(guesses: list[dict]) -> float:
    support = len(guesses)
    augmented = float(
        np.mean([np.mean(guess["score_aug"]) for guess in guesses])
    )
    return support - augmented


def _augmentation_quality(guesses: list[dict]) -> float:
    return -float(
        np.mean([np.mean(guess["score_aug"]) for guess in guesses])
    )


METRICS: dict[str, Callable[[list[dict]], float]] = {
    "kgmon": _kgmon,
    "augmentation_nll": _augmentation_quality,
}


def ranking(
    samples: dict,
    metric: str,
) -> tuple[list[tuple[float, np.ndarray]], dict[tuple, int]]:
    scorer = METRICS[metric]
    grouped = _groups(samples)
    ranked = sorted(
        (
            (scorer(guesses), np.asarray(guesses[0]["solution"]))
            for guesses in grouped.values()
        ),
        key=lambda item: (-float(item[0]), _hashable(item[1])),
    )
    ranks = {
        _hashable(grid): index
        for index, (_, grid) in enumerate(ranked, start=1)
    }
    return ranked, ranks


def select_output(
    *,
    pass_a: dict,
    pass_b: dict,
    attempt1: np.ndarray,
    attempt2: np.ndarray,
    top_k: int = 2,
    require_same_shape: bool = True,
) -> tuple[list[np.ndarray], dict]:
    appearance = Counter()
    borda = Counter()
    best_rank = {}
    grids = {}
    for samples in (pass_a, pass_b):
        for metric in METRICS:
            _, ranks = ranking(samples, metric)
            for key, rank in ranks.items():
                grids.setdefault(key, None)
                appearance[key] += rank <= top_k
                borda[key] += max(0, top_k + 1 - rank)
                best_rank[key] = min(best_rank.get(key, 999), rank)
        for sample in samples.values():
            key = _hashable(sample["solution"])
            grids[key] = np.asarray(sample["solution"])
    ordered = sorted(
        grids,
        key=lambda key: (
            appearance[key],
            borda[key],
            -best_rank[key],
            key,
        ),
        reverse=True,
    )
    first = np.asarray(attempt1)
    fallback = np.asarray(attempt2)
    choice = next(
        (
            grids[key]
            for key in ordered
            if not np.array_equal(grids[key], first)
            and (
                not require_same_shape
                or grids[key].shape == fallback.shape
            )
        ),
        fallback,
    )
    diagnostics = {
        "candidate_count": len(grids),
        "top_consensus_count": sum(
            value == 2 * len(METRICS) for value in appearance.values()
        ),
        "max_appearance": max(appearance.values(), default=0),
        "selected_changed_attempt2": not np.array_equal(
            choice,
            fallback,
        ),
    }
    return [first, choice], diagnostics


def select_all(
    decoded_results: dict,
    control_selection: dict,
) -> tuple[dict[str, list[np.ndarray]], dict[str, dict]]:
    primary = {}
    secondary = {}
    for output_key, samples in decoded_results.items():
        primary_samples = {
            sample_id: sample
            for sample_id, sample in samples.items()
            if ".p2" not in sample_id.split(".out", 1)[0]
        }
        secondary_samples = {
            sample_id: sample
            for sample_id, sample in samples.items()
            if ".p2" in sample_id.split(".out", 1)[0]
        }
        if primary_samples:
            primary[output_key] = primary_samples
        if secondary_samples:
            secondary[output_key] = secondary_samples
    selected = {}
    diagnostics = {}
    for output_key, guesses in control_selection.items():
        attempt1 = np.asarray(guesses[0])
        attempt2 = (
            np.asarray(guesses[1])
            if len(guesses) > 1
            else attempt1.copy()
        )
        selected[output_key], diagnostics[output_key] = select_output(
            pass_a=primary.get(output_key, {}),
            pass_b=secondary.get(output_key, {}),
            attempt1=attempt1,
            attempt2=attempt2,
        )
    return selected, diagnostics
