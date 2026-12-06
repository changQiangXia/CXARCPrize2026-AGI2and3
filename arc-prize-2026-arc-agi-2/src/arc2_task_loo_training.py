"""Build leave-one-demonstration-out rows for per-task ARC2 adaptation.

The regular TTT corpus repeats one prompt containing every demonstration and a
blank test query.  These extra rows hold out each visible demonstration in
turn, put it in the query position, and use its already-visible output as the
completion.  They therefore teach the same in-context reconstruction operation
that the model must perform on the hidden test input without reading any
evaluation or test answer.
"""

from __future__ import annotations

from typing import Any


def build_task_loo_dataset(
    puzzle_dataset: Any,
    *,
    n_augment: int = 1,
    seed: int = 73,
) -> Any:
    """Return augmented LOO examples for every task in ``puzzle_dataset``.

    ``n_augment=1`` creates eight D4/colour-permutation rows per held-out
    demonstration.  The caller decides how many of these rows to append to the
    ordinary TTT corpus.
    """
    if n_augment < 1:
        raise ValueError("n_augment must be positive")
    if not puzzle_dataset.keys:
        raise ValueError("puzzle dataset is empty")

    parts = []
    for task_offset, task_key in enumerate(puzzle_dataset.keys):
        task = puzzle_dataset.queries[task_key]
        demonstrations = task.get("train", [])
        if len(demonstrations) < 2:
            continue
        for heldout_index, heldout in enumerate(demonstrations):
            context = [
                pair
                for index, pair in enumerate(demonstrations)
                if index != heldout_index
            ]
            key = (
                f"loo_{task_key}_{heldout_index}"
                f"_s{seed}_t{task_offset}"
            )
            dataset = puzzle_dataset.__class__(
                queries={
                    key: {
                        "train": context,
                        "test": [{"input": heldout["input"]}],
                    }
                },
                replies={key: [heldout["output"]]},
                keys=[key],
            )
            parts.append(
                dataset.augment(
                    n=n_augment,
                    seed=seed + heldout_index,
                )
            )

    if not parts:
        return puzzle_dataset.__class__(
            queries={},
            replies={},
            keys=[],
        )
    return puzzle_dataset.__class__.append(*parts)


def append_task_loo_rows(
    base_dataset: Any,
    loo_dataset: Any,
) -> Any:
    """Append LOO rows to the regular task-TTT dataset."""
    if not loo_dataset.keys:
        return base_dataset
    return base_dataset.__class__.append(base_dataset, loo_dataset)
