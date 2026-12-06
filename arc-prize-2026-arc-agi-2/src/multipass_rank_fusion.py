"""Rank-vote fusion for two or more independent NVARC passes."""

from __future__ import annotations

import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
sys.path.insert(0, str(LOCAL_WORK))

from arc_decoder import hashable, ranked_kgmon  # noqa: E402


def ranked_passes(
    runs: dict[str, dict[str, dict]],
) -> dict[str, dict[str, list[tuple[float, np.ndarray]]]]:
    return {
        run_name: {
            output_key: ranked_kgmon(samples)
            for output_key, samples in samples_by_output.items()
        }
        for run_name, samples_by_output in runs.items()
    }


def select_multipass_rank_fusion(
    runs: dict[str, dict[str, dict]],
    *,
    quantile: float = 0.4,
    top_k: int = 6,
    n_guesses: int = 2,
) -> dict[str, list[np.ndarray]]:
    """Keep confident primary top-2; fuse uncertain outputs by per-pass rank."""
    if not runs:
        return {}
    ranked_by_run = ranked_passes(runs)
    primary_name = next(iter(runs))
    primary = ranked_by_run[primary_name]
    primary_confidences = [
        ranked[0][0] for ranked in primary.values() if ranked
    ]
    threshold = (
        float(np.quantile(primary_confidences, quantile))
        if primary_confidences
        else float("-inf")
    )
    output_keys = sorted(
        {
            output_key
            for output in ranked_by_run.values()
            for output_key in output
        }
    )
    selected: dict[str, list[np.ndarray]] = {}
    for output_key in output_keys:
        base = primary.get(output_key, [])
        if base and base[0][0] > threshold:
            selected[output_key] = [
                grid for _, grid in base[:n_guesses]
            ]
            continue

        fused: dict[tuple, dict] = {}
        for ranked in ranked_by_run.values():
            for rank, (_, grid) in enumerate(
                ranked.get(output_key, [])[:top_k],
                start=1,
            ):
                key = hashable(grid)
                entry = fused.setdefault(
                    key,
                    {
                        "grid": grid,
                        "top_votes": 0,
                        "best_reciprocal_rank": 0.0,
                    },
                )
                entry["top_votes"] += int(rank == 1)
                entry["best_reciprocal_rank"] = max(
                    entry["best_reciprocal_rank"],
                    1.0 / rank,
                )
        ordered = sorted(
            fused.values(),
            key=lambda entry: (
                -entry["top_votes"],
                -entry["best_reciprocal_rank"],
                hashable(entry["grid"]),
            ),
        )
        chosen = [entry["grid"] for entry in ordered[:n_guesses]]
        for ranked in ranked_by_run.values():
            for _, grid in ranked.get(output_key, []):
                if any(np.array_equal(grid, existing) for existing in chosen):
                    continue
                chosen.append(grid)
                if len(chosen) == n_guesses:
                    break
            if len(chosen) == n_guesses:
                break
        selected[output_key] = chosen
    return selected
