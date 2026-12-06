from __future__ import annotations

import numpy as np

from src.audit_arc2_greedy_fallback import (
    fill_only_vacant_attempts,
    group_generated_candidates,
    kgmon_score,
    rank_generated_candidates,
)


def _candidate(grid, source, score):
    return {
        "solution": grid,
        "source_view": source,
        "beam_score": 0.0,
        "score_aug": [score] * 8,
    }


def test_group_and_rank_prefers_support_then_nll() -> None:
    grouped = group_generated_candidates(
        [
            _candidate([[1]], "a", -3.0),
            _candidate([[1]], "b", -3.0),
            _candidate([[2]], "c", -1.0),
        ]
    )
    ranked = rank_generated_candidates(
        grouped,
        score_getter=kgmon_score,
    )
    assert [item["solution"] for item in ranked] == [[[1]], [[2]]]
    assert ranked[0]["support"] == 2


def test_fill_only_vacant_attempts_preserves_occupied_grid() -> None:
    attempts = [[[7]], [[0]]]
    replacements = [[[8]], [[9]]]
    filled, changed = fill_only_vacant_attempts(attempts, replacements)
    assert filled == [[[7]], [[8]]]
    assert changed == [1]


def test_fill_only_vacant_attempts_can_fill_both_empty_slots() -> None:
    attempts = [[[0]], [[0]]]
    replacements = [[[8]], [[9]]]
    filled, changed = fill_only_vacant_attempts(attempts, replacements)
    assert filled == [[[8]], [[9]]]
    assert changed == [0, 1]
