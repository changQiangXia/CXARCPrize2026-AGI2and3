"""Exact-rule-plus with an object-level D4/translate/recolour programme bank."""

from __future__ import annotations

from collections import deque

import exact_rule_library
import exact_rule_library_plus


Grid = list[list[int]]
Cell = tuple[int, int]
MAX_COMPONENTS = 7


def _background(grid: Grid) -> int:
    return exact_rule_library.mode_color(grid)


def _components(
    grid: Grid,
    background: int,
) -> tuple[tuple[int, frozenset[Cell]], ...]:
    height, width = len(grid), len(grid[0])
    seen = set()
    result = []
    for row in range(height):
        for column in range(width):
            color = grid[row][column]
            if color == background or (row, column) in seen:
                continue
            queue = deque([(row, column)])
            seen.add((row, column))
            cells = []
            while queue:
                current_row, current_column = queue.popleft()
                cells.append((current_row, current_column))
                for row_delta, column_delta in (
                    (-1, 0),
                    (1, 0),
                    (0, -1),
                    (0, 1),
                ):
                    next_row = current_row + row_delta
                    next_column = current_column + column_delta
                    point = next_row, next_column
                    if (
                        0 <= next_row < height
                        and 0 <= next_column < width
                        and point not in seen
                        and grid[next_row][next_column] == color
                    ):
                        seen.add(point)
                        queue.append(point)
            result.append((color, frozenset(cells)))
    return tuple(result)


def _transform(cells: frozenset[Cell], orientation: int) -> frozenset[Cell]:
    functions = (
        lambda row, column: (row, column),
        lambda row, column: (column, -row),
        lambda row, column: (-row, -column),
        lambda row, column: (-column, row),
        lambda row, column: (row, -column),
        lambda row, column: (-row, column),
        lambda row, column: (column, row),
        lambda row, column: (-column, -row),
    )
    function = functions[orientation]
    return frozenset(function(row, column) for row, column in cells)


def _normalize(cells: frozenset[Cell]) -> frozenset[Cell]:
    minimum_row = min(row for row, _ in cells)
    minimum_column = min(column for _, column in cells)
    return frozenset(
        (row - minimum_row, column - minimum_column)
        for row, column in cells
    )


def _top_left(cells: frozenset[Cell]) -> Cell:
    return (
        min(row for row, _ in cells),
        min(column for _, column in cells),
    )


def _pair_mappings(
    input_grid: Grid,
    output_grid: Grid,
) -> tuple[int, tuple[dict[int, tuple[int, int, int, int]], ...]] | None:
    input_background = _background(input_grid)
    output_background = _background(output_grid)
    inputs = _components(input_grid, input_background)
    outputs = _components(output_grid, output_background)
    if not inputs or len(inputs) != len(outputs):
        return None
    if len(inputs) > MAX_COMPONENTS:
        return None

    candidates = []
    for input_color, input_cells in inputs:
        choices = []
        target_shape = _normalize(input_cells)
        for output_index, (output_color, output_cells) in enumerate(outputs):
            output_shape = _normalize(output_cells)
            for orientation in range(8):
                transformed = _transform(input_cells, orientation)
                if _normalize(transformed) != output_shape:
                    continue
                transformed_top = _top_left(transformed)
                output_top = _top_left(output_cells)
                choices.append(
                    (
                        orientation,
                        output_top[0] - transformed_top[0],
                        output_top[1] - transformed_top[1],
                        output_color,
                        output_index,
                    )
                )
        if not choices:
            return None
        candidates.append((input_color, choices))

    found = {}
    used = set()
    mapping = {}

    def search(index: int) -> None:
        if len(found) >= 128:
            return
        if index == len(candidates):
            found[tuple(sorted(mapping.items()))] = dict(mapping)
            return
        input_color, choices = candidates[index]
        previous = mapping.get(input_color)
        for orientation, row_delta, column_delta, output_color, output_index in choices:
            entry = (
                orientation,
                row_delta,
                column_delta,
                output_color,
            )
            if previous is not None and previous != entry:
                continue
            if output_index in used:
                continue
            used.add(output_index)
            added = input_color not in mapping
            mapping[input_color] = entry
            search(index + 1)
            if added:
                mapping.pop(input_color, None)
            used.remove(output_index)

    search(0)
    return output_background, tuple(found.values())


def _apply_mapping(
    grid: Grid,
    background: int,
    mapping: dict[int, tuple[int, int, int, int]],
) -> Grid:
    height, width = len(grid), len(grid[0])
    output = [[background] * width for _ in range(height)]
    for color, cells in _components(grid, _background(grid)):
        entry = mapping.get(color)
        if entry is None:
            transformed = cells
            output_color = color
        else:
            orientation, row_delta, column_delta, output_color = entry
            transformed = frozenset(
                (row + row_delta, column + column_delta)
                for row, column in _transform(cells, orientation)
            )
        for row, column in transformed:
            if 0 <= row < height and 0 <= column < width:
                output[row][column] = output_color
    return output


def _mapping_programmes(task: dict) -> tuple[dict[int, tuple[int, int, int, int]], ...]:
    background = None
    candidates = ()
    for pair in task["train"]:
        inferred = _pair_mappings(pair["input"], pair["output"])
        if inferred is None:
            return ()
        pair_background, pair_candidates = inferred
        if background is None:
            background = pair_background
            candidates = pair_candidates
        else:
            if background != pair_background:
                return ()
            merged = {}
            for left in candidates:
                for right in pair_candidates:
                    combined = dict(left)
                    if any(
                        color in combined and combined[color] != entry
                        for color, entry in right.items()
                    ):
                        continue
                    combined.update(right)
                    merged[tuple(sorted(combined.items()))] = combined
                    if len(merged) >= 256:
                        break
                if len(merged) >= 256:
                    break
            candidates = tuple(merged.values())
        if not candidates:
            return ()
    return candidates


def _object_d4_predictions(task: dict, test_input: Grid) -> dict[str, Grid]:
    programmes = _mapping_programmes(task)
    if not programmes:
        return {}
    background = None
    for pair in task["train"]:
        inferred = _pair_mappings(pair["input"], pair["output"])
        if inferred is None:
            return {}
        background = inferred[0]
        break
    if background is None:
        return {}
    predictions = {}
    for mapping in programmes:
        if not mapping:
            continue
        if not all(
            _apply_mapping(pair["input"], background, mapping)
            == pair["output"]
            for pair in task["train"]
        ):
            continue
        prediction = _apply_mapping(test_input, background, mapping)
        if exact_rule_library.valid_grid(prediction):
            signature = tuple(
                (color, *entry)
                for color, entry in sorted(mapping.items())
            )
            predictions[f"object_d4:{background}:{signature}"] = prediction
    return predictions


def exact_predictions(task: dict, test_input: Grid) -> dict[str, Grid]:
    predictions = exact_rule_library_plus.exact_predictions(
        task,
        test_input,
    )
    predictions.update(_object_d4_predictions(task, test_input))
    return predictions


def valid_grid(grid: object) -> bool:
    return exact_rule_library_plus.valid_grid(grid)
