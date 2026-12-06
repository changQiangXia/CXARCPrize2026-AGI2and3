"""MIT-0 exact-rule library plus four audited color-mapped rules."""

from __future__ import annotations

import copy

import exact_rule_library


Grid = list[list[int]]


def _prediction(
    function,
    train: list[dict],
    test_input: Grid,
) -> Grid | None:
    try:
        produced = [
            function(copy.deepcopy(pair["input"]))
            for pair in train
        ]
    except Exception:
        return None
    direct = all(
        prediction is not None
        and prediction == pair["output"]
        for prediction, pair in zip(produced, train)
    )
    if direct:
        prediction = function(copy.deepcopy(test_input))
    else:
        try:
            mapping = exact_rule_library.infer_color_map(train, function)
            if mapping is None:
                return None
            base = function(copy.deepcopy(test_input))
            if base is None:
                return None
            prediction = exact_rule_library.apply_color_map(base, mapping)
        except Exception:
            return None
    if prediction is None or not exact_rule_library.valid_grid(prediction):
        return None
    return prediction


SUPPLEMENTAL_RULES = {
    "mark_double_background_vertical_separator_three": (
        exact_rule_library.mark_double_background_vertical_separator_three
    ),
    "union_vertical_panels_across_separator_three": (
        exact_rule_library.union_vertical_panels_across_separator_three
    ),
    "mark_double_background_horizontal_separator_eight": (
        exact_rule_library.mark_double_background_horizontal_separator_eight
    ),
    "mark_double_background_horizontal_separator_three": (
        exact_rule_library.mark_double_background_horizontal_separator_three
    ),
}


def supplemental_predictions(
    task: dict,
    test_input: Grid,
) -> dict[str, Grid]:
    predictions = {}
    for name, function in SUPPLEMENTAL_RULES.items():
        prediction = _prediction(function, task["train"], test_input)
        if prediction is not None:
            predictions[f"supplemental:{name}"] = prediction
    predictions.update(_verantyx_predictions(task, test_input))
    return predictions


def _mod_copy_flip(
    grid: Grid,
    repeat_rows: int,
    repeat_columns: int,
) -> Grid:
    height = len(grid)
    width = len(grid[0])
    output = []
    for row in range(height * repeat_rows):
        block_row = row // height
        source_row = row % height
        output_row = []
        for column in range(width * repeat_columns):
            source_column = column % width
            if block_row % 2 == 1:
                source_column = width - 1 - source_column
            output_row.append(grid[source_row][source_column])
        output.append(output_row)
    return output


def _mod_copy_flip_prediction(
    train: list[dict],
    test_input: Grid,
) -> Grid | None:
    ratios = set()
    for pair in train:
        input_grid = pair["input"]
        output_grid = pair["output"]
        in_h, in_w = len(input_grid), len(input_grid[0])
        out_h, out_w = len(output_grid), len(output_grid[0])
        if out_h % in_h or out_w % in_w:
            return None
        ratios.add((out_h // in_h, out_w // in_w))
    if len(ratios) != 1:
        return None
    repeat_rows, repeat_columns = next(iter(ratios))
    if repeat_rows == repeat_columns == 1:
        return None
    for pair in train:
        if (
            _mod_copy_flip(
                pair["input"],
                repeat_rows,
                repeat_columns,
            )
            != pair["output"]
        ):
            return None
    return _mod_copy_flip(
        test_input,
        repeat_rows,
        repeat_columns,
    )


def _fill_enclosed(
    grid: Grid,
    background: int,
    wall: int,
    fill: int,
) -> Grid:
    height, width = len(grid), len(grid[0])
    reachable: set[tuple[int, int]] = set()
    queue: list[tuple[int, int]] = []
    for row in range(height):
        for column in range(width):
            if (
                row in (0, height - 1)
                or column in (0, width - 1)
            ) and grid[row][column] == background:
                reachable.add((row, column))
                queue.append((row, column))
    cursor = 0
    while cursor < len(queue):
        row, column = queue[cursor]
        cursor += 1
        for row_delta, column_delta in (
            (-1, 0),
            (1, 0),
            (0, -1),
            (0, 1),
        ):
            next_row = row + row_delta
            next_column = column + column_delta
            point = next_row, next_column
            if (
                0 <= next_row < height
                and 0 <= next_column < width
                and point not in reachable
                and grid[next_row][next_column] == background
            ):
                reachable.add(point)
                queue.append(point)
    output = [row[:] for row in grid]
    for row in range(height):
        for column in range(width):
            if (
                grid[row][column] == background
                and (row, column) not in reachable
            ):
                output[row][column] = fill
    return output


def _fill_enclosed_predictions(
    train: list[dict],
    test_input: Grid,
) -> dict[str, Grid]:
    background = exact_rule_library.mode_color(train[0]["input"])
    fill_colors = set()
    for pair in train:
        if (
            len(pair["input"]) != len(pair["output"])
            or len(pair["input"][0]) != len(pair["output"][0])
        ):
            return {}
        for input_row, output_row in zip(
            pair["input"],
            pair["output"],
        ):
            for input_value, output_value in zip(
                input_row,
                output_row,
            ):
                if (
                    input_value == background
                    and output_value != background
                ):
                    fill_colors.add(output_value)
                elif input_value != output_value:
                    return {}
    predictions = {}
    palette = {
        value
        for pair in train
        for row in pair["input"]
        for value in row
    }
    for fill in sorted(fill_colors):
        for wall in sorted(palette - {background, fill}):
            if all(
                _fill_enclosed(
                    pair["input"],
                    background,
                    wall,
                    fill,
                )
                == pair["output"]
                for pair in train
            ):
                predictions[
                    f"verantyx:fill_enclosed:bg={background}:"
                    f"wall={wall}:fill={fill}"
                ] = _fill_enclosed(
                    test_input,
                    background,
                    wall,
                    fill,
                )
    return predictions


def _verantyx_predictions(
    task: dict,
    test_input: Grid,
) -> dict[str, Grid]:
    predictions = {}
    copied = _mod_copy_flip_prediction(task["train"], test_input)
    if copied is not None and exact_rule_library.valid_grid(copied):
        predictions["verantyx:mod_copy_flip"] = copied
    for name, grid in _fill_enclosed_predictions(
        task["train"],
        test_input,
    ).items():
        if exact_rule_library.valid_grid(grid):
            predictions[name] = grid
    return predictions


def exact_predictions(task: dict, test_input: Grid) -> dict[str, Grid]:
    predictions = exact_rule_library.exact_predictions(task, test_input)
    predictions.update(supplemental_predictions(task, test_input))
    return predictions


def valid_grid(grid: object) -> bool:
    return exact_rule_library.valid_grid(grid)
