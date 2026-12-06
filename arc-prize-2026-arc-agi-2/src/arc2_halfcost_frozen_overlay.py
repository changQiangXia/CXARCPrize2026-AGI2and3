"""Freeze the primary half-cost top 1 and diversify only attempt 2."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import numpy as np


def _key(grid: np.ndarray) -> tuple[tuple[int, ...], ...]:
    return tuple(
        tuple(int(value) for value in row)
        for row in np.asarray(grid)
    )


def overlay_frozen_primary(
    primary: dict[str, list[np.ndarray]],
    pooled: dict[str, list[np.ndarray]],
) -> tuple[dict[str, list[np.ndarray]], dict[str, dict[str, Any]]]:
    """Keep primary rank 1 and use the best distinct pooled candidate for slot 2."""
    selected = {}
    diagnostics = {}
    for key in sorted(set(primary) | set(pooled)):
        first = next(iter(primary.get(key, [])), None)
        if first is None:
            first = next(iter(pooled.get(key, [])), None)
        if first is None:
            selected[key] = []
            diagnostics[key] = {
                "source": "empty",
                "frozen_primary": False,
                "changed_second": False,
            }
            continue

        first_array = np.asarray(first)
        first_key = _key(first_array)
        second = next(
            (
                np.asarray(candidate)
                for candidate in pooled.get(key, [])
                if _key(np.asarray(candidate)) != first_key
            ),
            None,
        )
        second_source = "pooled_novel"
        if second is None:
            second = next(
                (
                    np.asarray(candidate)
                    for candidate in primary.get(key, [])
                    if _key(np.asarray(candidate)) != first_key
                ),
                first_array,
            )
            second_source = (
                "primary_secondary"
                if _key(np.asarray(second)) != first_key
                else "duplicate_fallback"
            )
        selected[key] = [first_array, np.asarray(second)]
        diagnostics[key] = {
            "source": second_source,
            "frozen_primary": key in primary,
            "changed_second": (
                key in pooled
                and bool(pooled[key])
                and _key(np.asarray(second)) != first_key
            ),
        }
    return selected, diagnostics
