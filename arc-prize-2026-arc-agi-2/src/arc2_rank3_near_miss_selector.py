"""Conservative cross-pool near-miss rescue for rank-3 candidates."""

from __future__ import annotations

import copy
from typing import Any

import numpy as np

try:
    from src.arc2_confident_diversity_selector import (
        _hash,
        rank_grids,
        split_passes,
    )
except ImportError:
    from arc2_confident_diversity_selector import (
        _hash,
        rank_grids,
        split_passes,
    )


def _support(samples: dict[str, dict], grid: np.ndarray) -> int:
    target = _hash(np.asarray(grid))
    return sum(
        _hash(np.asarray(sample["solution"])) == target
        for sample in samples.values()
    )


def overlay_rank3_near_miss(
    *,
    control_samples: dict[str, dict[str, dict]],
    adapter_samples: dict[str, dict[str, dict]],
    baseline_submission: dict,
    max_rank: int = 3,
    min_base_support: int = 3,
    min_adapter_support: int = 2,
    max_attempt1_hamming: float = 0.10,
    max_base_top_support_ratio: float = 0.35,
    max_adapter_top_support_ratio: float = 0.40,
) -> tuple[dict, dict[str, dict[str, Any]]]:
    """Fill attempt 2 only with a tightly gated rank-3 cross-pool near miss."""
    if max_rank < 1:
        raise ValueError("max_rank must be positive")
    if not 0 <= max_attempt1_hamming <= 1:
        raise ValueError("max_attempt1_hamming must be in [0, 1]")
    submission = copy.deepcopy(baseline_submission)
    diagnostics: dict[str, dict[str, Any]] = {}
    for output_key in sorted(set(control_samples) & set(adapter_samples)):
        task, index_text = output_key.rsplit("_", 1)
        index = int(index_text)
        if task not in submission or index >= len(submission[task]):
            continue
        attempt1 = np.asarray(submission[task][index]["attempt_1"])
        attempt2 = np.asarray(submission[task][index]["attempt_2"])
        base_samples = control_samples[output_key]
        adapter_pool = adapter_samples[output_key]
        base_ranked = rank_grids(base_samples)
        adapter_ranked = rank_grids(adapter_pool)
        if not base_ranked or not adapter_ranked:
            continue
        if not np.array_equal(base_ranked[0], attempt1):
            continue
        if not np.array_equal(adapter_ranked[0], attempt1):
            continue
        base_top_support = _support(base_samples, attempt1)
        adapter_top_support = _support(adapter_pool, attempt1)
        base_top_ratio = base_top_support / max(len(base_samples), 1)
        adapter_top_ratio = adapter_top_support / max(len(adapter_pool), 1)
        diagnostics[output_key] = {
            "selected": False,
            "base_top_support_ratio": base_top_ratio,
            "adapter_top_support_ratio": adapter_top_ratio,
        }
        if (
            base_top_ratio > max_base_top_support_ratio
            or adapter_top_ratio > max_adapter_top_support_ratio
        ):
            continue
        base_rank = {
            _hash(grid): rank
            for rank, grid in enumerate(base_ranked, start=1)
            if rank <= max_rank
        }
        adapter_rank = {
            _hash(grid): rank
            for rank, grid in enumerate(adapter_ranked, start=1)
            if rank <= max_rank
        }
        candidates: list[tuple[int, int, int, np.ndarray]] = []
        for key, base_rank_value in base_rank.items():
            if key not in adapter_rank:
                continue
            grid = next(
                (
                    np.asarray(value)
                    for value in base_ranked
                    if _hash(np.asarray(value)) == key
                ),
                None,
            )
            if grid is None or grid.shape != attempt1.shape:
                continue
            if np.array_equal(grid, attempt1) or np.array_equal(grid, attempt2):
                continue
            hamming = float(np.mean(grid != attempt1))
            if hamming > max_attempt1_hamming:
                continue
            if _support(base_samples, grid) < min_base_support:
                continue
            if _support(adapter_pool, grid) < min_adapter_support:
                continue
            candidates.append(
                (
                    base_rank_value + adapter_rank[key],
                    base_rank_value,
                    adapter_rank[key],
                    grid,
                )
            )
        if not candidates:
            continue
        _, base_rank_value, adapter_rank_value, selected = min(
            candidates,
            key=lambda row: (row[0], row[1], row[2], row[3].tobytes()),
        )
        submission[task][index]["attempt_2"] = selected.tolist()
        diagnostics[output_key].update(
            {
                "selected": True,
                "base_rank": base_rank_value,
                "adapter_rank": adapter_rank_value,
                "attempt1_hamming": float(np.mean(selected != attempt1)),
                "base_support": _support(base_samples, selected),
                "adapter_support": _support(adapter_pool, selected),
            }
        )
    return submission, diagnostics


def overlay_rank3_near_miss_from_decoded(
    decoded_results: dict[str, dict[str, dict]],
    baseline_submission: dict,
    **kwargs: Any,
) -> tuple[dict, dict[str, dict[str, Any]]]:
    """Adapt decoded A/B/C samples to the cross-pool selector interface."""
    control_samples = {}
    adapter_samples = {}
    for output_key, samples in decoded_results.items():
        primary, base_secondary, adapter_secondary = split_passes(samples)
        control_samples[output_key] = {
            **primary,
            **base_secondary,
        }
        adapter_samples[output_key] = adapter_secondary
    return overlay_rank3_near_miss(
        control_samples=control_samples,
        adapter_samples=adapter_samples,
        baseline_submission=baseline_submission,
        **kwargs,
    )
