"""Small, task-blind helpers for ARC2 shape-constrained decoding."""

from __future__ import annotations

import numpy as np


DIGIT_IDS = frozenset(range(10))
NEWLINE_ID = 10
EOS_ID = 15


def strict_identity_shape(
    train: list[dict],
    test_input: list[list[int]],
) -> tuple[int, int] | None:
    """Return the test-input shape when every demonstration preserves shape."""
    if not train:
        return None
    for pair in train:
        if np.shape(pair["input"]) != np.shape(pair["output"]):
            return None
    expected = tuple(map(int, np.shape(test_input)))
    if len(expected) != 2 or any(size <= 0 or size > 30 for size in expected):
        return None
    return expected


def allowed_shape_token_ids(
    shape: tuple[int, int],
    output_index: int,
) -> frozenset[int]:
    """Allowed ARC token ids at one constrained output position."""
    rows, columns = map(int, shape)
    if rows <= 0 or columns <= 0:
        raise ValueError("shape dimensions must be positive")
    body_length = rows * columns + rows - 1
    if output_index < 0:
        raise ValueError("output_index must be non-negative")
    if output_index == body_length:
        return frozenset({EOS_ID})
    if output_index > body_length:
        return frozenset()
    row_position = output_index % (columns + 1)
    if row_position < columns:
        return DIGIT_IDS
    return frozenset({NEWLINE_ID})


def constrained_output_length(shape: tuple[int, int]) -> int:
    rows, columns = shape
    return rows * columns + rows


def tokens_match_shape(tokens: list[int], shape: tuple[int, int]) -> bool:
    body = list(tokens)
    if body and body[-1] == EOS_ID:
        body.pop()
    expected = constrained_output_length(shape) - 1
    if len(body) != expected:
        return False
    return all(
        token in allowed_shape_token_ids(shape, index)
        for index, token in enumerate(body)
    )

