"""ID-agnostic expert for framed objects that compact left or right.

The expert recognizes grids made from solid rectangular frames with a
single-colour interior.  It learns a per-frame-colour horizontal direction
from the demonstrations, verifies that the learned rule reconstructs every
demonstration exactly, and otherwise abstains.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np


@dataclass(frozen=True)
class Frame:
    row: int
    column: int
    height: int
    width: int
    border_color: int
    interior_color: int


class Abstain(ValueError):
    """The demonstrated rule is missing, ambiguous, or unsafe."""


def _as_grid(value: object) -> np.ndarray:
    grid = np.asarray(value, dtype=int)
    if (
        grid.ndim != 2
        or grid.shape[0] == 0
        or grid.shape[1] == 0
        or grid.min() < 0
        or grid.max() > 9
    ):
        raise Abstain("Malformed ARC grid")
    return grid


def background_color(grid: np.ndarray) -> int:
    """Return the dominant colour with deterministic tie-breaking."""

    counts = Counter(int(value) for value in grid.ravel())
    return min(counts, key=lambda color: (-counts[color], color))


def _candidate_frames(grid: np.ndarray, background: int) -> list[Frame]:
    height, width = grid.shape
    candidates: set[Frame] = set()
    for row in range(height):
        for column in range(width):
            border = int(grid[row, column])
            if border == background:
                continue
            for object_height in range(3, height - row + 1):
                if any(
                    int(grid[scan_row, column]) != border
                    for scan_row in range(row, row + object_height)
                ):
                    continue
                for object_width in range(3, width - column + 1):
                    patch = grid[
                        row : row + object_height,
                        column : column + object_width,
                    ]
                    if not (
                        np.all(patch[0] == border)
                        and np.all(patch[-1] == border)
                        and np.all(patch[:, 0] == border)
                        and np.all(patch[:, -1] == border)
                    ):
                        continue
                    interior_values = set(
                        int(value)
                        for value in patch[1:-1, 1:-1].ravel()
                    )
                    if len(interior_values) != 1:
                        continue
                    interior = next(iter(interior_values))
                    if interior in {background, border}:
                        continue
                    candidates.add(
                        Frame(
                            row=row,
                            column=column,
                            height=object_height,
                            width=object_width,
                            border_color=border,
                            interior_color=interior,
                        )
                    )
    return sorted(
        candidates,
        key=lambda frame: (
            -(frame.height * frame.width),
            frame.row,
            frame.column,
            frame.height,
            frame.width,
            frame.border_color,
            frame.interior_color,
        ),
    )


def _overlaps(first: Frame, second: Frame, *, first_column: int | None = None) -> bool:
    first_col = first.column if first_column is None else first_column
    return not (
        first.row + first.height <= second.row
        or second.row + second.height <= first.row
        or first_col + first.width <= second.column
        or second.column + second.width <= first_col
    )


def _overlaps_at(
    first: Frame,
    first_column: int,
    second: Frame,
    second_column: int,
) -> bool:
    return not (
        first.row + first.height <= second.row
        or second.row + second.height <= first.row
        or first_column + first.width <= second_column
        or second_column + second.width <= first_column
    )


def detect_frames(grid: object, background: int | None = None) -> tuple[np.ndarray, int, list[Frame]]:
    """Detect a complete non-overlapping cover of framed objects."""

    value = _as_grid(grid)
    background = (
        background_color(value)
        if background is None
        else int(background)
    )
    candidates = _candidate_frames(value, background)
    chosen: list[Frame] = []
    for candidate in candidates:
        if any(_overlaps(candidate, frame) for frame in chosen):
            continue
        chosen.append(candidate)
    if not chosen:
        raise Abstain("No framed objects")

    covered = np.zeros(value.shape, dtype=bool)
    for frame in chosen:
        covered[
            frame.row : frame.row + frame.height,
            frame.column : frame.column + frame.width,
        ] = True
    if np.any((value != background) & ~covered):
        raise Abstain("Unexplained non-background pixels")

    reconstructed = np.full_like(value, background)
    for frame in chosen:
        reconstructed[
            frame.row : frame.row + frame.height,
            frame.column : frame.column + frame.width,
        ] = frame.border_color
        reconstructed[
            frame.row + 1 : frame.row + frame.height - 1,
            frame.column + 1 : frame.column + frame.width - 1,
        ] = frame.interior_color
    if not np.array_equal(reconstructed, value):
        raise Abstain("Frame cover does not reconstruct input")
    return value, background, sorted(
        chosen,
        key=lambda frame: (
            frame.row,
            frame.column,
            frame.height,
            frame.width,
            frame.border_color,
            frame.interior_color,
        ),
    )


def infer_horizontal_directions(
    training_pairs: Sequence[dict],
) -> dict[int, int]:
    """Infer a consistent left/right direction for each frame border colour."""

    if not training_pairs:
        raise Abstain("No demonstrations")
    observed: dict[int, set[int]] = defaultdict(set)
    for pair in training_pairs:
        source, background, before = detect_frames(pair["input"])
        target = _as_grid(pair["output"])
        if background_color(target) != background:
            raise Abstain("Background changed")
        _, target_background, after = detect_frames(target, background)
        if target_background != background or len(before) != len(after):
            raise Abstain("Frame count changed")

        signature_before: dict[tuple, list[Frame]] = defaultdict(list)
        signature_after: dict[tuple, list[Frame]] = defaultdict(list)
        for frame in before:
            signature_before[
                (
                    frame.row,
                    frame.height,
                    frame.width,
                    frame.border_color,
                    frame.interior_color,
                )
            ].append(frame)
        for frame in after:
            signature_after[
                (
                    frame.row,
                    frame.height,
                    frame.width,
                    frame.border_color,
                    frame.interior_color,
                )
            ].append(frame)
        if set(signature_before) != set(signature_after):
            raise Abstain("Frame signatures changed")
        for signature, source_frames in signature_before.items():
            target_frames = signature_after[signature]
            if len(source_frames) != len(target_frames):
                raise Abstain("Duplicate frame count changed")
            source_columns = sorted(frame.column for frame in source_frames)
            target_columns = sorted(frame.column for frame in target_frames)
            for source_column, target_column in zip(
                source_columns,
                target_columns,
                strict=True,
            ):
                delta = target_column - source_column
                if delta == 0:
                    if source_column == 0:
                        direction = -1
                    elif source_column + signature[2] == target.shape[1]:
                        direction = 1
                    else:
                        raise Abstain(
                            "Stationary non-terminal framed object"
                        )
                else:
                    direction = -1 if delta < 0 else 1
                observed[signature[3]].add(direction)

    directions: dict[int, int] = {}
    for color, values in observed.items():
        if len(values) != 1:
            raise Abstain("Inconsistent horizontal direction")
        directions[color] = next(iter(values))
    return directions


def _pack_group(
    frames: Iterable[Frame],
    direction: int,
    grid_width: int,
) -> list[tuple[Frame, int]]:
    group = list(frames)
    placed: list[tuple[Frame, int]] = []
    ordered = sorted(
        group,
        key=lambda frame: (
            frame.column if direction < 0 else -frame.column,
            frame.row,
            frame.height,
            frame.width,
        ),
    )
    for frame in ordered:
        target = 0 if direction < 0 else grid_width - frame.width
        scan_step = 1 if direction < 0 else -1
        while any(
            _overlaps_at(frame, target, other, other_column)
            for other, other_column in placed
        ):
            target += scan_step
            if target < 0 or target + frame.width > grid_width:
                raise Abstain("Framed-object packing exhausted canvas")
        placed.append((frame, target))
    return placed


def apply_horizontal_motion(
    grid: object,
    directions: dict[int, int],
) -> np.ndarray:
    """Apply the learned direction map to one input grid."""

    source, background, frames = detect_frames(grid)
    if any(frame.border_color not in directions for frame in frames):
        raise Abstain("Direction absent for a frame colour")
    destination = source.copy()
    for frame in frames:
        destination[
            frame.row : frame.row + frame.height,
            frame.column : frame.column + frame.width,
        ] = background

    placed: list[tuple[Frame, int]] = []
    for direction in (-1, 1):
        group = [
            frame
            for frame in frames
            if directions[frame.border_color] == direction
        ]
        placed.extend(_pack_group(group, direction, source.shape[1]))

    occupied = np.zeros(source.shape, dtype=bool)
    for frame, column in placed:
        patch_mask = occupied[
            frame.row : frame.row + frame.height,
            column : column + frame.width,
        ]
        if patch_mask.any():
            raise Abstain("Final framed objects overlap")
        patch_mask[:] = True
        destination[
            frame.row : frame.row + frame.height,
            column : column + frame.width,
        ] = frame.border_color
        destination[
            frame.row + 1 : frame.row + frame.height - 1,
            column + 1 : column + frame.width - 1,
        ] = frame.interior_color
    return destination


def predict_candidates(task: dict) -> list[np.ndarray]:
    """Return one prediction per test input, or abstain if unsafe."""

    training_pairs = task.get("train")
    tests = task.get("test")
    if not isinstance(training_pairs, list) or not isinstance(tests, list):
        raise Abstain("Malformed task")
    directions = infer_horizontal_directions(training_pairs)
    for pair in training_pairs:
        predicted = apply_horizontal_motion(pair["input"], directions)
        if not np.array_equal(predicted, np.asarray(pair["output"])):
            raise Abstain("Learned rule misses a demonstration")
    if not tests:
        raise Abstain("No test input")
    predictions = []
    for test in tests:
        prediction = apply_horizontal_motion(test["input"], directions)
        predictions.append(prediction)
    return predictions
