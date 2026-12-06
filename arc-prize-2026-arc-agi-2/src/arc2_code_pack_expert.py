"""Task-agnostic 2x2 code-panel polyomino packing expert."""

from __future__ import annotations

import math
from collections import Counter
from typing import Iterable

import numpy as np

try:
    from src.arc2_connector_assembly_expert import (
        Grid,
        _background,
        _pieces,
    )
except ImportError:
    from connector_assembly_expert import (
        Grid,
        _background,
        _pieces,
    )


def _orientations(
    mask: frozenset[tuple[int, int]],
    *,
    globally_reflected: bool,
) -> list[frozenset[tuple[int, int]]]:
    outputs: set[frozenset[tuple[int, int]]] = set()
    current = {
        (row, -column if globally_reflected else column)
        for row, column in mask
    }
    for _ in range(4):
        top = min(row for row, _ in current)
        left = min(column for _, column in current)
        outputs.add(
            frozenset(
                (row - top, column - left)
                for row, column in current
            )
        )
        current = {
            (column, -row)
            for row, column in current
        }
    return sorted(outputs)


def _pack(
    template: frozenset[tuple[int, int]],
    sources: list[frozenset[tuple[int, int]]],
    *,
    globally_reflected: bool,
    max_nodes: int = 200_000,
) -> tuple[dict[int, tuple[tuple[int, int], frozenset[tuple[int, int]]]] | None, dict]:
    area = len(template) + sum(len(source) for source in sources)
    side = math.isqrt(area)
    if side * side != area or side > 30:
        return None, {"status": "abstain", "reason": "area not square"}
    if (
        max(row for row, _ in template) >= side
        or max(column for _, column in template) >= side
    ):
        return None, {"status": "abstain", "reason": "template does not fit"}

    board = set(template)
    placement: dict[
        int,
        tuple[tuple[int, int], frozenset[tuple[int, int]]],
    ] = {-1: ((0, 0), template)}
    orientation_options = [
        _orientations(
            source,
            globally_reflected=globally_reflected,
        )
        for source in sources
    ]
    results: list[dict] = []
    nodes = 0

    def search(remaining: set[int]) -> None:
        nonlocal nodes
        nodes += 1
        if nodes > max_nodes or len(results) >= 2:
            return
        if not remaining:
            if len(board) == area:
                results.append(dict(placement))
            return
        first = next(
            (row, column)
            for row in range(side)
            for column in range(side)
            if (row, column) not in board
        )
        for index in sorted(remaining):
            for shape in orientation_options[index]:
                for anchor_row, anchor_column in shape:
                    origin_row = first[0] - anchor_row
                    origin_column = first[1] - anchor_column
                    cells = {
                        (row + origin_row, column + origin_column)
                        for row, column in shape
                    }
                    if (
                        any(
                            row < 0
                            or row >= side
                            or column < 0
                            or column >= side
                            for row, column in cells
                        )
                        or cells & board
                    ):
                        continue
                    board.update(cells)
                    placement[index] = (
                        (origin_row, origin_column),
                        shape,
                    )
                    remaining.remove(index)
                    search(remaining)
                    remaining.add(index)
                    placement.pop(index)
                    board.difference_update(cells)
                    if nodes > max_nodes or len(results) >= 2:
                        return

    search(set(range(len(sources))))
    diagnostics = {
        "side": side,
        "nodes": nodes,
        "solutions": len(results),
        "exhausted": nodes <= max_nodes,
    }
    if nodes > max_nodes:
        diagnostics["status"] = "abstain_search_limit"
        return None, diagnostics
    if len(results) != 1:
        diagnostics["status"] = "abstain_not_unique"
        return None, diagnostics
    diagnostics["status"] = "unique"
    return results[0], diagnostics


def _solve(
    grid: Grid,
    *,
    globally_reflected: bool,
) -> tuple[Grid | None, dict]:
    background = _background(grid)
    pieces = _pieces(grid, background)
    multicolor = [
        index
        for index, piece in enumerate(pieces)
        if len({value for _, _, value in piece.cells}) > 1
    ]
    if len(multicolor) != 1:
        return None, {"status": "abstain", "reason": "no unique code panel"}
    template_index = multicolor[0]
    template = pieces[template_index]
    color_counts = Counter(value for _, _, value in template.cells)
    marker = min(
        color_counts,
        key=lambda value: (-color_counts[value], value),
    )
    code_cells = [
        (row, column, value)
        for row, column, value in template.cells
        if value != marker
    ]
    if (
        len(code_cells) != 4
        or len({value for _, _, value in code_cells}) != 4
    ):
        return None, {
            "status": "abstain",
            "reason": "code panel is not 2x2",
        }
    code_rows = sorted({row for row, _, _ in code_cells})
    code_columns = sorted({column for _, column, _ in code_cells})
    if (
        len(code_rows) != 2
        or len(code_columns) != 2
        or {
            (row, column)
            for row, column, _ in code_cells
        }
        != {
            (row, column)
            for row in code_rows
            for column in code_columns
        }
    ):
        return None, {
            "status": "abstain",
            "reason": "code panel coordinates are not 2x2",
        }
    code = {
        (row - code_rows[0], column - code_columns[0]): value
        for row, column, value in code_cells
    }
    sources = [
        piece
        for index, piece in enumerate(pieces)
        if index != template_index
    ]
    if (
        len(sources) != 3
        or any(
            len({value for _, _, value in piece.cells}) != 1
            for piece in sources
        )
    ):
        return None, {
            "status": "abstain",
            "reason": "expected three monochrome source pieces",
        }
    template_mask = frozenset(
        (row, column)
        for row, column, _ in template.cells
    )
    source_masks = [
        frozenset((row, column) for row, column, _ in piece.cells)
        for piece in sources
    ]
    packing, diagnostics = _pack(
        template_mask,
        source_masks,
        globally_reflected=globally_reflected,
    )
    if packing is None:
        return None, diagnostics
    side = diagnostics["side"]
    rendered = [[background] * side for _ in range(side)]
    for row, column in template_mask:
        rendered[row][column] = code[(0, 0)]

    source_indices = sorted(index for index in packing if index != -1)
    top_right = [
        index
        for index in source_indices
        if packing[index][0][0] == 0 and packing[index][0][1] > 0
    ]
    bottom_left = [
        index
        for index in source_indices
        if packing[index][0][1] == 0 and packing[index][0][0] > 0
    ]
    if len(top_right) != 1 or len(bottom_left) != 1:
        return None, {
            "status": "abstain",
            "reason": "TR/BL placement not unique",
            **diagnostics,
        }
    color_by_source = {
        top_right[0]: code[(0, 1)],
        bottom_left[0]: code[(1, 0)],
    }
    for index in source_indices:
        color = color_by_source.get(index, code[(1, 1)])
        (origin_row, origin_column), shape = packing[index]
        for row, column in shape:
            rendered[row + origin_row][column + origin_column] = color
    diagnostics["status"] = "unique"
    diagnostics["globally_reflected"] = globally_reflected
    diagnostics["code"] = {
        f"{row},{column}": value
        for (row, column), value in sorted(code.items())
    }
    return rendered, diagnostics


def _transform(grid: Grid, orientation: int) -> Grid:
    value = np.asarray(grid, dtype=int)
    if orientation >= 4:
        value = value.T
    value = np.rot90(value, orientation % 4)
    return value.tolist()


def _inverse_transform(grid: Grid, orientation: int) -> Grid:
    value = np.asarray(grid, dtype=int)
    value = np.rot90(value, -(orientation % 4))
    if orientation >= 4:
        value = value.T
    return value.tolist()


def expert_guess(
    train_pairs: list[dict],
    test_input: Grid,
) -> tuple[Grid | None, dict]:
    """Return one code-panel packing prediction, or abstain."""
    candidates: dict[str, tuple[Grid, dict]] = {}
    orientation_diagnostics = []
    for orientation in range(8):
        diagnostics_for_arm = []
        valid = True
        for pair in train_pairs:
            transformed_grid = _transform(pair["input"], orientation)
            transformed_output = _transform(pair["output"], orientation)
            prediction, diagnostics = _solve(
                transformed_grid,
                globally_reflected=False,
            )
            diagnostics_for_arm.append(diagnostics)
            if prediction != transformed_output:
                valid = False
                break
        orientation_diagnostics.append(
            {
                "orientation": orientation,
                "valid": valid,
                "pairs": diagnostics_for_arm,
            }
        )
        if not valid:
            continue
        prediction, diagnostics = _solve(
            _transform(test_input, orientation),
            globally_reflected=False,
        )
        if prediction is None:
            continue
        restored = _inverse_transform(prediction, orientation)
        key = repr(restored)
        candidates[key] = (
            restored,
            {
                "orientation": orientation,
                "test": diagnostics,
            },
        )
    if len(candidates) != 1:
        return None, {
            "status": "abstain",
            "reason": (
                "no valid global orientation"
                if not candidates
                else "multiple global orientations disagree"
            ),
            "orientations": orientation_diagnostics,
            "candidate_count": len(candidates),
        }
    prediction, selected_diagnostics = next(iter(candidates.values()))
    return prediction, {
        "status": "confident",
        "expert": "code_pack",
        "orientations": orientation_diagnostics,
        "selected": selected_diagnostics,
    }
