"""Trust adapter novelty only after its top-1 reproduces the primary top-1."""

from __future__ import annotations

import copy
from typing import Any

import numpy as np

try:
    from src.arc2_confident_diversity_selector import (
        Selection,
        _hash,
        rank_grids,
        split_passes,
        view_support,
    )
except ImportError:
    from arc2_confident_diversity_selector import (
        Selection,
        _hash,
        rank_grids,
        split_passes,
        view_support,
    )


# ANCHOR_APPENDIX_START
def select_output_anchored(samples: dict[str, dict]) -> Selection:
    primary, base_secondary, adapter_secondary = split_passes(samples)
    base_samples = {**primary, **base_secondary}
    primary_ranked = rank_grids(primary)
    base_ranked = rank_grids(base_samples)
    adapter_ranked = rank_grids(adapter_secondary)
    if not base_ranked and not adapter_ranked:
        return Selection(
            (),
            {
                "source": "empty",
                "top1_support": 0,
                "view_count": 0,
                "adapter_anchor_in_primary": False,
            },
        )
    if not base_ranked:
        return Selection(
            tuple(adapter_ranked[:2]),
            {
                "source": "alternate_only",
                "top1_support": 0,
                "view_count": 0,
                "adapter_anchor_in_primary": False,
            },
        )
    attempt1 = primary_ranked[0] if primary_ranked else base_ranked[0]
    attempt2 = next(
        (
            grid
            for grid in base_ranked
            if not np.array_equal(grid, attempt1)
        ),
        None,
    )
    support, views = view_support(base_samples, attempt1)
    anchored = bool(
        primary_ranked
        and adapter_ranked
        and _hash(primary_ranked[0]) == _hash(adapter_ranked[0])
    )
    diagnostics = {
        "source": "primary",
        "top1_support": support,
        "view_count": views,
        "alternate_filled": False,
        "adapter_anchor_in_primary": anchored,
    }
    if views and support / views >= 0.75:
        control_hashes = {
            _hash(np.asarray(sample["solution"], dtype=int))
            for sample in base_samples.values()
        }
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
        if replacement is not None and anchored:
            attempt2 = replacement
            diagnostics["source"] = "anchored_primary_plus_alternate"
            diagnostics["alternate_filled"] = True
        elif replacement is not None and attempt2 is not None:
            diagnostics["alternate_rejected_unanchored"] = True
    if attempt2 is None:
        attempt2 = next(
            (
                grid
                for grid in adapter_ranked
                if not np.array_equal(grid, attempt1)
            ),
            attempt1,
        )
    return Selection((attempt1, attempt2), diagnostics)


def select_all_anchored(
    decoded_results: dict[str, dict[str, dict]],
) -> tuple[dict[str, list[np.ndarray]], dict[str, dict[str, Any]]]:
    selected = {}
    diagnostics = {}
    for output_key, samples in decoded_results.items():
        selection = select_output_anchored(samples)
        selected[output_key] = [
            np.asarray(grid) for grid in selection.attempts
        ]
        diagnostics[output_key] = selection.diagnostics
    return selected, diagnostics


def overlay_anchored_novelty(
    decoded_results: dict[str, dict[str, dict]],
    baseline_submission: dict,
    *,
    min_support_ratio: float = 0.75,
    max_novel_rank: int | None = 2,
    min_novel_support: int = 1,
    skip_full_support: bool = False,
) -> tuple[dict, dict[str, dict[str, Any]]]:
    """Change only a strictly anchored adapter-novel attempt 2.

    The two development gains both used adapter rank 2.  The default cap
    prevents a rank-3+ novel grid from consuming the second slot merely
    because the adapter's top-1 happens to match the incumbent.
    """
    if max_novel_rank is not None and max_novel_rank < 1:
        raise ValueError("max_novel_rank must be positive or None")
    if min_novel_support < 1:
        raise ValueError("min_novel_support must be positive")
    submission = copy.deepcopy(baseline_submission)
    diagnostics: dict[str, dict[str, Any]] = {}
    for output_key, samples in decoded_results.items():
        primary, base_secondary, adapter_secondary = split_passes(samples)
        if not adapter_secondary:
            continue
        task, index_text = output_key.rsplit("_", 1)
        index = int(index_text)
        if task not in submission or index >= len(submission[task]):
            continue
        attempt1 = np.asarray(submission[task][index]["attempt_1"])
        attempt2 = np.asarray(submission[task][index]["attempt_2"])
        primary_ranked = rank_grids(primary)
        adapter_ranked = rank_grids(adapter_secondary)
        if not primary_ranked or not adapter_ranked:
            continue
        if not np.array_equal(primary_ranked[0], attempt1):
            diagnostics[output_key] = {
                "selected": False,
                "reason": "baseline_attempt1_differs_from_primary_top1",
            }
            continue
        anchor_match = _hash(adapter_ranked[0]) == _hash(attempt1)
        base_samples = {**primary, **base_secondary}
        support, views = view_support(base_samples, attempt1)
        diagnostics[output_key] = {
            "selected": False,
            "top1_support": support,
            "view_count": views,
            "adapter_anchor_in_primary": anchor_match,
        }
        if skip_full_support and views and support == views:
            diagnostics[output_key]["full_support_frozen"] = True
            continue
        if (
            not views
            or support / views < min_support_ratio
            or not anchor_match
        ):
            continue
        control_hashes = {
            _hash(np.asarray(sample["solution"]))
            for sample in base_samples.values()
        }
        shapes = {attempt1.shape, attempt2.shape}
        replacement = None
        replacement_rank = None
        replacement_support = None
        for rank, grid in enumerate(adapter_ranked, start=1):
            if max_novel_rank is not None and rank > max_novel_rank:
                break
            support_count = sum(
                _hash(np.asarray(sample["solution"])) == _hash(grid)
                for sample in adapter_secondary.values()
            )
            if (
                _hash(grid) not in control_hashes
                and grid.shape in shapes
                and not np.array_equal(grid, attempt1)
                and not np.array_equal(grid, attempt2)
                and support_count >= min_novel_support
            ):
                replacement = grid
                replacement_rank = rank
                replacement_support = support_count
                break
        diagnostics[output_key]["alternate_rejected_unanchored"] = False
        if replacement is not None:
            submission[task][index]["attempt_2"] = replacement.tolist()
            diagnostics[output_key]["selected"] = True
            diagnostics[output_key]["novel_adapter_rank"] = replacement_rank
            diagnostics[output_key]["novel_adapter_support"] = replacement_support
            diagnostics[output_key]["source"] = (
                "anchored_baseline_plus_alternate"
            )
    return submission, diagnostics


# ANCHOR_APPENDIX_END

select_output = select_output_anchored
select_all = select_all_anchored
