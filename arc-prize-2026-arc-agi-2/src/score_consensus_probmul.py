"""Zero-compute ARC2 selector: preserve agreed kgmon order, else use probmul."""

from __future__ import annotations

from typing import Any

import numpy as np


def score_consensus_probmul(
    guesses: dict[str, dict],
    *,
    score_kgmon,
    score_full_probmul_3,
):
    """Return two attempts using a selector-agreement gate.

    Both component rankers consume the same decoded candidates. When their
    top-1 grids agree, keep the incumbent kgmon ordering. When they disagree,
    use the full probabilistic ordering. Empty or one-sided inputs fail open
    to whichever ranking is available.
    """

    kgmon = score_kgmon(guesses)
    probmul = score_full_probmul_3(guesses)
    if not kgmon:
        return probmul
    if not probmul:
        return kgmon
    if np.array_equal(np.asarray(kgmon[0]), np.asarray(probmul[0])):
        return kgmon
    return probmul


def selector_decision(
    guesses: dict[str, dict],
    *,
    score_kgmon,
    score_full_probmul_3,
) -> dict[str, Any]:
    """Return diagnostics without changing the selected ranking."""

    kgmon = score_kgmon(guesses)
    probmul = score_full_probmul_3(guesses)
    agrees = (
        bool(kgmon)
        and bool(probmul)
        and np.array_equal(
            np.asarray(kgmon[0]),
            np.asarray(probmul[0]),
        )
    )
    return {
        "top1_agree": agrees,
        "chosen": "kgmon" if agrees or not probmul else "probmul",
        "kgmon_count": len(kgmon),
        "probmul_count": len(probmul),
    }

