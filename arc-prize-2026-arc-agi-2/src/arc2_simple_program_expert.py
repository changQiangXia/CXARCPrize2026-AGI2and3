"""Small, ID-agnostic ARC program portfolio with exact demonstration gates.

The expert accepts a rule only when it reproduces every demonstration exactly.
If several valid rules disagree on a test prediction, the expert abstains.
"""

from __future__ import annotations

from collections import Counter
from typing import Callable, Iterable, Sequence

import numpy as np


class Abstain(ValueError):
    """No unique demonstration-complete rule exists."""


def _grid(value: object) -> np.ndarray:
    result = np.asarray(value, dtype=int)
    if (
        result.ndim != 2
        or result.shape[0] == 0
        or result.shape[1] == 0
        or result.min() < 0
        or result.max() > 9
    ):
        raise Abstain("Malformed grid")
    return result


def _background(grid: np.ndarray) -> int:
    counts = Counter(int(value) for value in grid.ravel())
    return min(counts, key=lambda colour: (-counts[colour], colour))


def _crop_nonbackground(grid: object) -> np.ndarray:
    value = _grid(grid)
    background = _background(value)
    rows, columns = np.where(value != background)
    if len(rows) == 0:
        raise Abstain("No non-background pixels")
    return value[
        rows.min() : rows.max() + 1,
        columns.min() : columns.max() + 1,
    ].copy()


def _components(grid: np.ndarray) -> list[list[tuple[int, int]]]:
    background = _background(grid)
    seen = np.zeros(grid.shape, dtype=bool)
    components = []
    for row, column in zip(*np.where(grid != background)):
        row = int(row)
        column = int(column)
        if seen[row, column]:
            continue
        stack = [(row, column)]
        seen[row, column] = True
        points = []
        while stack:
            current_row, current_column = stack.pop()
            points.append((current_row, current_column))
            for delta_row, delta_column in (
                (-1, 0),
                (1, 0),
                (0, -1),
                (0, 1),
            ):
                next_row = current_row + delta_row
                next_column = current_column + delta_column
                if (
                    0 <= next_row < grid.shape[0]
                    and 0 <= next_column < grid.shape[1]
                    and grid[next_row, next_column] != background
                    and not seen[next_row, next_column]
                ):
                    seen[next_row, next_column] = True
                    stack.append((next_row, next_column))
        components.append(points)
    return components


def _crop_component(grid: object, *, largest: bool) -> np.ndarray:
    value = _grid(grid)
    components = _components(value)
    if not components:
        raise Abstain("No foreground component")
    ordered = sorted(components, key=len, reverse=largest)
    if len(ordered) > 1 and len(ordered[0]) == len(ordered[1]):
        raise Abstain("Ambiguous component size")
    points = ordered[0]
    rows = [point[0] for point in points]
    columns = [point[1] for point in points]
    return value[
        min(rows) : max(rows) + 1,
        min(columns) : max(columns) + 1,
    ].copy()


def _crop_largest_component(grid: object) -> np.ndarray:
    return _crop_component(grid, largest=True)


def _crop_smallest_component(grid: object) -> np.ndarray:
    return _crop_component(grid, largest=False)


def _identity(grid: object) -> np.ndarray:
    return _grid(grid).copy()


def _rot90(grid: object) -> np.ndarray:
    return np.rot90(_grid(grid))


def _rot180(grid: object) -> np.ndarray:
    return np.rot90(_grid(grid), 2)


def _rot270(grid: object) -> np.ndarray:
    return np.rot90(_grid(grid), 3)


def _flipud(grid: object) -> np.ndarray:
    return np.flipud(_grid(grid))


def _fliplr(grid: object) -> np.ndarray:
    return np.fliplr(_grid(grid))


def _transpose(grid: object) -> np.ndarray:
    return _grid(grid).T.copy()


def _antitranspose(grid: object) -> np.ndarray:
    return np.rot90(np.fliplr(_grid(grid)), 3)


def _gravity(grid: object, direction: str) -> np.ndarray:
    value = _grid(grid)
    background = _background(value)
    result = np.full_like(value, background)
    if direction in {"up", "down"}:
        for column in range(value.shape[1]):
            colours = [
                int(value[row, column])
                for row in range(value.shape[0])
                if value[row, column] != background
            ]
            rows = (
                range(value.shape[0] - len(colours), value.shape[0])
                if direction == "down"
                else range(len(colours))
            )
            for row, colour in zip(rows, colours, strict=True):
                result[row, column] = colour
    else:
        for row in range(value.shape[0]):
            colours = [
                int(value[row, column])
                for column in range(value.shape[1])
                if value[row, column] != background
            ]
            columns = (
                range(value.shape[1] - len(colours), value.shape[1])
                if direction == "right"
                else range(len(colours))
            )
            for column, colour in zip(columns, colours, strict=True):
                result[row, column] = colour
    return result


def _component_size_rank_recolour(
    grid: object,
    mapping: dict[int, int],
) -> np.ndarray:
    value = _grid(grid)
    background = _background(value)
    components = _components(value)
    if not components:
        raise Abstain("No foreground components")
    ordered = sorted(
        range(len(components)),
        key=lambda index: (
            len(components[index]),
            tuple(components[index]),
        ),
    )
    result = np.full_like(value, background)
    for rank, index in enumerate(ordered):
        if rank not in mapping:
            raise Abstain("Unseen component rank")
        for row, column in components[index]:
            result[row, column] = mapping[rank]
    return result


def _fit_component_size_rank(
    training_pairs: Sequence[dict],
) -> Callable[[np.ndarray], np.ndarray] | None:
    mapping: dict[int, int] = {}
    for pair in training_pairs:
        source = _grid(pair["input"])
        target = _grid(pair["output"])
        if source.shape != target.shape:
            return None
        background = _background(source)
        components = _components(source)
        if not components:
            return None
        ordered = sorted(
            range(len(components)),
            key=lambda index: (
                len(components[index]),
                tuple(components[index]),
            ),
        )
        covered = np.zeros(source.shape, dtype=bool)
        for rank, index in enumerate(ordered):
            cells = components[index]
            covered[tuple(np.asarray(cells).T)] = True
            colours = {
                int(target[row, column])
                for row, column in cells
            }
            if len(colours) != 1:
                return None
            colour = next(iter(colours))
            if rank in mapping and mapping[rank] != colour:
                return None
            mapping[rank] = colour
        if not np.all(target[~covered] == background):
            return None

    def apply(grid: object) -> np.ndarray:
        return _component_size_rank_recolour(grid, mapping)

    if not _rule_fits(apply, training_pairs):
        return None
    return apply


DIRECT_RULES: dict[str, Callable[[object], np.ndarray]] = {
    "identity": _identity,
    "rot90": _rot90,
    "rot180": _rot180,
    "rot270": _rot270,
    "flipud": _flipud,
    "fliplr": _fliplr,
    "transpose": _transpose,
    "antitranspose": _antitranspose,
    "crop_nonbackground": _crop_nonbackground,
    "crop_largest_component": _crop_largest_component,
    "crop_smallest_component": _crop_smallest_component,
    "gravity_up": lambda grid: _gravity(grid, "up"),
    "gravity_down": lambda grid: _gravity(grid, "down"),
    "gravity_left": lambda grid: _gravity(grid, "left"),
    "gravity_right": lambda grid: _gravity(grid, "right"),
}


def _rule_fits(
    rule: Callable[[np.ndarray], np.ndarray],
    training_pairs: Sequence[dict],
) -> bool:
    try:
        return all(
            np.array_equal(
                rule(pair["input"]),
                _grid(pair["output"]),
            )
            for pair in training_pairs
        )
    except Abstain:
        return False


def _color_mapping(
    training_pairs: Sequence[dict],
) -> Callable[[np.ndarray], np.ndarray] | None:
    mapping: dict[int, int] = {}
    for pair in training_pairs:
        source = _grid(pair["input"])
        target = _grid(pair["output"])
        if source.shape != target.shape:
            return None
        for before, after in zip(
            source.ravel(),
            target.ravel(),
            strict=True,
        ):
            key = int(before)
            value = int(after)
            if key in mapping and mapping[key] != value:
                return None
            mapping[key] = value

    def apply(grid: object) -> np.ndarray:
        value = _grid(grid)
        if any(int(colour) not in mapping for colour in value.ravel()):
            raise Abstain("Unseen colour in test input")
        result = np.empty_like(value)
        for source_colour, target_colour in mapping.items():
            result[value == source_colour] = target_colour
        return result

    if not _rule_fits(apply, training_pairs):
        return None
    return apply


def _constant_rule(
    training_pairs: Sequence[dict],
) -> Callable[[np.ndarray], np.ndarray] | None:
    if not training_pairs:
        return None
    expected = _grid(training_pairs[0]["output"])
    if not all(
        np.array_equal(_grid(pair["output"]), expected)
        for pair in training_pairs
    ):
        return None
    return lambda grid: expected.copy()


def matching_rules(task: dict) -> list[tuple[str, Callable[[np.ndarray], np.ndarray]]]:
    pairs = task.get("train")
    if not isinstance(pairs, list) or not pairs:
        raise Abstain("No demonstrations")
    rules = [
        (name, rule)
        for name, rule in DIRECT_RULES.items()
        if _rule_fits(rule, pairs)
    ]
    color = _color_mapping(pairs)
    if color is not None:
        rules.append(("colour_map", color))
    component_rank = _fit_component_size_rank(pairs)
    if component_rank is not None:
        rules.append(("component_size_rank_recolour", component_rank))
    constant = _constant_rule(pairs)
    if constant is not None:
        rules.append(("constant_output", constant))
    return rules


def predict_candidates(task: dict) -> list[np.ndarray]:
    tests = task.get("test")
    if not isinstance(tests, list) or not tests:
        raise Abstain("No test inputs")
    rules = matching_rules(task)
    if not rules:
        raise Abstain("No demonstration-complete rule")
    proposals = []
    for name, rule in rules:
        predictions = []
        for test in tests:
            try:
                predictions.append(rule(test["input"]))
            except Abstain:
                break
        else:
            proposals.append((name, predictions))
    if not proposals:
        raise Abstain("No rule applies to every test input")
    first = proposals[0][1]
    if not all(
        len(predictions) == len(first)
        and all(
            np.array_equal(left, right)
            for left, right in zip(predictions, first, strict=True)
        )
        for _, predictions in proposals[1:]
    ):
        raise Abstain("Valid rules disagree")
    return first
