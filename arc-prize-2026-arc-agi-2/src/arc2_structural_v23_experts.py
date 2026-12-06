"""Verified structural experts introduced by public ARC2 Boyko V23.

Source:
``evgendvorkin/arc-2-2026-6-6-local-boyko-nvarc``

The two rules are task-ID agnostic.  A rule is admitted only when it
reconstructs every demonstration in the task and remains unique and exact in
leave-one-demonstration-out validation.  The caller may use a confident output
only for ``attempt_2``.
"""

from __future__ import annotations

from collections import Counter
from itertools import permutations


def rot(grid: list[list[int]]) -> list[list[int]]:
    return [list(row) for row in zip(*grid)][::-1]


def rotate(grid: list[list[int]], turns: int) -> list[list[int]]:
    for _ in range(turns):
        grid = rot(grid)
    return grid


def diagonal(
    grid: list[list[int]],
    line: int,
    ray: int,
) -> list[list[int]]:
    height, width = len(grid), len(grid[0])
    counts = Counter(value for row in grid for value in row)
    background = counts.most_common(1)[0][0]
    if (
        background in (line, ray)
        or len(counts) > 3
        or counts[background] <= height * width // 2
    ):
        raise ValueError("palette")

    points = [
        (row, column)
        for row in range(height)
        for column in range(width)
        if grid[row][column] == line
    ]
    if len(points) < 2:
        raise ValueError("endpoints")

    output = [row[:] for row in grid]
    segments: list[tuple[list[tuple[int, int]], int]] = []
    for index, (row, column) in enumerate(points):
        for other_row, other_column in points[index + 1 :]:
            if (
                other_row > row
                and abs(other_column - column) == other_row - row
            ):
                direction = 1 if other_column > column else -1
                path = [
                    (row + step, column + direction * step)
                    for step in range(other_row - row + 1)
                ]
                if any(
                    grid[path_row][path_column]
                    not in (background, line, ray)
                    for path_row, path_column in path
                ):
                    raise ValueError("blocked")
                segments.append((path, direction))

    if not segments:
        raise ValueError("no aligned endpoints")

    # Rays overwrite a line at their crossing.  Original markers persist.
    for path, _ in segments:
        for row, column in path:
            output[row][column] = line
    for path, direction in segments:
        for row, column in path:
            if grid[row][column] != ray:
                continue
            for step in range(-max(height, width), max(height, width) + 1):
                ray_row = row + step
                ray_column = column - direction * step
                if 0 <= ray_row < height and 0 <= ray_column < width:
                    output[ray_row][ray_column] = ray

    for row in range(height):
        for column in range(width):
            if grid[row][column] != background:
                output[row][column] = grid[row][column]
    return output


def channel(grid: list[list[int]]) -> list[list[int]]:
    height, width = len(grid), len(grid[0])
    counts = Counter(value for row in grid for value in row)
    background = counts.most_common(1)[0][0]
    wall = next(
        (value for value, _ in counts.most_common() if value != background),
        None,
    )
    if wall is None or counts[background] <= height * width // 2:
        raise ValueError("palette")

    boundary_rows = [
        (
            row_index,
            [
                column
                for column, value in enumerate(row)
                if value == wall
            ],
        )
        for row_index, row in enumerate(grid)
    ]
    boundary_rows = [
        (row_index, columns)
        for row_index, columns in boundary_rows
        if columns
    ]
    if len(boundary_rows) < 4:
        raise ValueError("short boundary")

    top, cap = boundary_rows[0]
    bottom, end = boundary_rows[-1]
    if (
        cap != list(range(min(cap), max(cap) + 1))
        or len(cap) < 3
        or len(end) > 2
    ):
        raise ValueError("cap/opening")
    if [row for row, _ in boundary_rows] != list(range(top, bottom + 1)):
        raise ValueError("disconnected rows")

    bounds = [
        (min(columns), max(columns))
        for _, columns in boundary_rows
    ]
    if len(end) == 1:
        left, right = bounds[-2]
        if right == width - 1 and abs(end[0] - left) <= 1:
            bounds[-1] = (end[0], width)
        elif left == 0 and abs(end[0] - right) <= 1:
            bounds[-1] = (-1, end[0])
        else:
            raise ValueError("unexplained single endpoint")
    end = list(bounds[-1])
    if end[1] - end[0] < 2:
        raise ValueError("closed opening")

    inside = Counter(
        grid[row][column]
        for row, columns in boundary_rows[1:]
        for column in range(min(columns) + 1, max(columns))
        if grid[row][column] not in (background, wall)
    )
    if not inside:
        raise ValueError("no fill seed")
    colors = inside.most_common()
    if len(colors) > 1 and colors[0][1] == colors[1][1]:
        raise ValueError("ambiguous seed")
    fill = colors[0][0]

    def period(side: int) -> int:
        values = [bound[side] for bound in bounds]
        terminal = values[-1]
        run_length = 1
        while run_length < len(values) and values[-run_length - 1] == terminal:
            run_length += 1
        direction = -1 if side == 0 else 1
        if (
            run_length >= len(values)
            or terminal - values[-run_length - 1] != direction
        ):
            raise ValueError("opening not diverging")
        index = run_length
        preceding = 0
        while (
            index < len(values)
            and values[-index - 1] == terminal - direction
        ):
            index += 1
            preceding += 1
        if preceding != run_length:
            raise ValueError("irregular terminal step")
        return run_length

    left_period = period(0)
    right_period = period(1)
    output = [row[:] for row in grid]
    blocked: set[int] = set()
    for row in range(top + 1, height):
        if row <= bottom:
            left, right = bounds[row - top]
        else:
            delta = row - bottom
            left = end[0] - (delta + left_period - 1) // left_period
            right = end[1] + (delta + right_period - 1) // right_period
        for column in range(max(0, left + 1), min(width, right)):
            if grid[row][column] not in (background, fill, wall):
                blocked.add(column)
            if (
                column not in blocked
                and grid[row][column] == background
            ):
                output[row][column] = fill
    return output


def apply(grid: list[list[int]], model: tuple) -> list[list[int]]:
    if model[0] == "diagonal":
        return diagonal(grid, model[1], model[2])
    if model[0] == "channel":
        outputs = []
        for turns in range(4):
            try:
                output = rotate(channel(rotate(grid, turns)), (-turns) % 4)
            except (ValueError, IndexError, StopIteration):
                continue
            if output not in outputs:
                outputs.append(output)
        if len(outputs) != 1:
            raise ValueError("channel orientation ambiguous")
        return outputs[0]
    raise ValueError("unknown model")


def fit(train: list[dict]) -> list[tuple]:
    if not train or any(
        len(pair["input"]) != len(pair["output"])
        or len(pair["input"][0]) != len(pair["output"][0])
        for pair in train
    ):
        return []
    palette = {
        value
        for pair in train
        for row in pair["input"]
        for value in row
    }
    models: list[tuple] = [
        ("diagonal", first, second)
        for first, second in permutations(sorted(palette), 2)
    ]
    models.append(("channel",))
    valid = []
    for model in models:
        try:
            if all(
                apply(pair["input"], model) == pair["output"]
                for pair in train
            ):
                valid.append(model)
        except (ValueError, IndexError, StopIteration):
            pass
    return valid


def expert_guess(
    train: list[dict],
    query: list[list[int]],
) -> tuple[list[list[int]] | None, dict]:
    models = fit(train)
    if not models:
        return None, {"status": "abstain", "reason": "no exact fit"}

    for index, pair in enumerate(train):
        remaining_models = fit(train[:index] + train[index + 1 :])
        outputs = []
        for model in remaining_models:
            try:
                output = apply(pair["input"], model)
            except (ValueError, IndexError, StopIteration):
                continue
            if output not in outputs:
                outputs.append(output)
        if outputs != [pair["output"]]:
            return None, {
                "status": "abstain",
                "reason": "LOO not unique/exact",
            }

    outputs = []
    for model in models:
        try:
            output = apply(query, model)
        except (ValueError, IndexError, StopIteration):
            continue
        if output not in outputs:
            outputs.append(output)
    if len(outputs) != 1:
        return None, {
            "status": "abstain",
            "reason": "query ambiguous/unsupported",
        }
    return outputs[0], {
        "status": "confident",
        "models": models,
        "loo": len(train),
    }
