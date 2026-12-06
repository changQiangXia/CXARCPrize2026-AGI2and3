"""Deterministic ARC candidate generator used as an offline safety baseline.

The solver deliberately favors rules that reproduce every demonstration pair.
It is not a replacement for a learned ARC system; it provides a transparent
baseline and a fallback candidate generator for ensembles.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence

Grid = list[list[int]]
Rule = Callable[[Grid], Grid | None]


def rotate(grid: Grid) -> Grid:
    return [list(row) for row in zip(*grid[::-1])]


def rotate_180(grid: Grid) -> Grid:
    return [row[::-1] for row in grid[::-1]]


def rotate_270(grid: Grid) -> Grid:
    return [list(row) for row in zip(*grid)][::-1]


def flip_horizontal(grid: Grid) -> Grid:
    return grid[::-1]


def flip_vertical(grid: Grid) -> Grid:
    return [row[::-1] for row in grid]


def transpose(grid: Grid) -> Grid:
    return [list(row) for row in zip(*grid)]


def anti_transpose(grid: Grid) -> Grid:
    return rotate_180(transpose(grid))


GEOMETRIES: dict[str, Callable[[Grid], Grid]] = {
    "identity": lambda grid: grid,
    "rotate_90": rotate,
    "rotate_180": rotate_180,
    "rotate_270": rotate_270,
    "flip_horizontal": flip_horizontal,
    "flip_vertical": flip_vertical,
    "transpose": transpose,
    "anti_transpose": anti_transpose,
}


def border_color(grid: Grid) -> int:
    values = (
        grid[0]
        + grid[-1]
        + [row[0] for row in grid]
        + [row[-1] for row in grid]
    )
    return Counter(values).most_common(1)[0][0]


def crop_non_background(grid: Grid) -> Grid:
    background = border_color(grid)
    cells = [
        (r, c)
        for r, row in enumerate(grid)
        for c, value in enumerate(row)
        if value != background
    ]
    if not cells:
        return grid
    top = min(r for r, _ in cells)
    bottom = max(r for r, _ in cells)
    left = min(c for _, c in cells)
    right = max(c for _, c in cells)
    return [row[left : right + 1] for row in grid[top : bottom + 1]]


def crop_largest_component(grid: Grid) -> Grid:
    """Return the bounding box of the largest same-color connected component."""
    height = len(grid)
    width = len(grid[0])
    seen: set[tuple[int, int]] = set()
    best: list[tuple[int, int]] = []
    for row in range(height):
        for col in range(width):
            if (row, col) in seen:
                continue
            color = grid[row][col]
            component: list[tuple[int, int]] = []
            stack = [(row, col)]
            seen.add((row, col))
            while stack:
                current_row, current_col = stack.pop()
                component.append((current_row, current_col))
                for next_row, next_col in (
                    (current_row - 1, current_col),
                    (current_row + 1, current_col),
                    (current_row, current_col - 1),
                    (current_row, current_col + 1),
                ):
                    if (
                        0 <= next_row < height
                        and 0 <= next_col < width
                        and (next_row, next_col) not in seen
                        and grid[next_row][next_col] == color
                    ):
                        seen.add((next_row, next_col))
                        stack.append((next_row, next_col))
            if len(component) > len(best):
                best = component
    if not best:
        return grid
    top = min(r for r, _ in best)
    bottom = max(r for r, _ in best)
    left = min(c for _, c in best)
    right = max(c for _, c in best)
    return [row[left : right + 1] for row in grid[top : bottom + 1]]


def strip_uniform_border(grid: Grid, layers: int) -> Grid | None:
    if layers <= 0 or len(grid) <= 2 * layers or len(grid[0]) <= 2 * layers:
        return None
    result = grid
    for _ in range(layers):
        color = border_color(result)
        border = (
            result[0]
            + result[-1]
            + [row[0] for row in result]
            + [row[-1] for row in result]
        )
        if any(value != color for value in border):
            return None
        result = [row[1:-1] for row in result[1:-1]]
    return result


def fit_color_map(source: Grid, target: Grid) -> dict[int, int] | None:
    if len(source) != len(target) or len(source[0]) != len(target[0]):
        return None
    mapping: dict[int, int] = {}
    for source_row, target_row in zip(source, target):
        for source_value, target_value in zip(source_row, target_row):
            previous = mapping.get(source_value)
            if previous is not None and previous != target_value:
                return None
            mapping[source_value] = target_value
    return mapping


def recolor(grid: Grid, mapping: dict[int, int]) -> Grid:
    return [[mapping.get(value, value) for value in row] for row in grid]


def same_shape(source: Grid, target: Grid) -> bool:
    return len(source) == len(target) and len(source[0]) == len(target[0])


def tile_plain(grid: Grid, row_repeats: int, col_repeats: int) -> Grid:
    return [row * col_repeats for row in grid] * row_repeats


def tile_mirror(grid: Grid, row_repeats: int, col_repeats: int) -> Grid:
    base = grid
    if col_repeats > 1:
        base = [row + row[::-1] if col_repeats == 2 else row * col_repeats for row in base]
    if row_repeats > 1:
        base = base + base[::-1] if row_repeats == 2 else base * row_repeats
    return base


def scale_nearest(grid: Grid, row_scale: int, col_scale: int) -> Grid:
    return [
        [value for value in row for _ in range(col_scale)]
        for row in grid
        for _ in range(row_scale)
    ]


def downsample_uniform(grid: Grid, row_scale: int, col_scale: int) -> Grid | None:
    if row_scale <= 1 or col_scale <= 1:
        return None
    height = len(grid)
    width = len(grid[0])
    if height % row_scale or width % col_scale:
        return None
    result: Grid = []
    for row in range(0, height, row_scale):
        output_row: list[int] = []
        for col in range(0, width, col_scale):
            values = {
                grid[r][c]
                for r in range(row, row + row_scale)
                for c in range(col, col + col_scale)
            }
            if len(values) != 1:
                return None
            output_row.append(values.pop())
        result.append(output_row)
    return result


def crop_fixed(grid: Grid, height: int, width: int, anchor: str) -> Grid | None:
    if height > len(grid) or width > len(grid[0]):
        return None
    anchors = {
        "top_left": (0, 0),
        "top_right": (0, len(grid[0]) - width),
        "bottom_left": (len(grid) - height, 0),
        "bottom_right": (len(grid) - height, len(grid[0]) - width),
        "center": ((len(grid) - height) // 2, (len(grid[0]) - width) // 2),
    }
    top, left = anchors[anchor]
    return [row[left : left + width] for row in grid[top : top + height]]


@dataclass(frozen=True)
class Candidate:
    name: str
    rule: Rule
    priority: int


def pixel_distance(left: Grid, right: Grid) -> int:
    if not same_shape(left, right):
        return max(len(left) * len(left[0]), len(right) * len(right[0]))
    return sum(a != b for left_row, right_row in zip(left, right) for a, b in zip(left_row, right_row))


def fit_candidates(train_pairs: Sequence[dict[str, Grid]]) -> list[tuple[tuple[int, int, int], Candidate]]:
    """Return rules ranked by demonstration exact matches, then pixel error."""
    candidates: list[Candidate] = []

    for name, geometry in GEOMETRIES.items():
        candidates.append(Candidate(name, geometry, 0))

    for name, geometry in GEOMETRIES.items():
        mappings = [
            fit_color_map(geometry(pair["input"]), pair["output"])
            for pair in train_pairs
        ]
        if any(mapping is None for mapping in mappings):
            continue
        merged: dict[int, int] = {}
        compatible = True
        for mapping in mappings:
            assert mapping is not None
            for source, target in mapping.items():
                if source in merged and merged[source] != target:
                    compatible = False
                    break
                merged[source] = target
        if compatible:
            candidates.append(
                Candidate(
                    f"{name}+recolor",
                    lambda grid, geometry=geometry, mapping=merged: recolor(
                        geometry(grid), mapping
                    ),
                    1,
                )
            )

    same_size_mappings = [fit_color_map(pair["input"], pair["output"]) for pair in train_pairs]
    if all(mapping is not None for mapping in same_size_mappings):
        merged = {}
        compatible = True
        for mapping in same_size_mappings:
            assert mapping is not None
            for source, target in mapping.items():
                if source in merged and merged[source] != target:
                    compatible = False
                    break
                merged[source] = target
        if compatible:
            candidates.append(
                Candidate("recolor", lambda grid, mapping=merged: recolor(grid, mapping), 0)
            )

    outputs = [pair["output"] for pair in train_pairs]
    if outputs and all(output == outputs[0] for output in outputs):
        candidates.append(Candidate("constant_output", lambda grid: outputs[0], 0))

    candidates.extend(
        [
            Candidate("crop_non_background", crop_non_background, 2),
            Candidate("crop_largest_component", crop_largest_component, 4),
        ]
    )

    for layers in range(1, 5):
        candidates.append(
            Candidate(
                f"strip_border_{layers}",
                lambda grid, layers=layers: strip_uniform_border(grid, layers),
                2,
            )
        )

    target_shapes = {(len(pair["output"]), len(pair["output"][0])) for pair in train_pairs}
    if len(target_shapes) == 1:
        target_height, target_width = target_shapes.pop()
        for anchor in ("top_left", "top_right", "bottom_left", "bottom_right", "center"):
            candidates.append(
                Candidate(
                    f"crop_fixed_{anchor}",
                    lambda grid, height=target_height, width=target_width, anchor=anchor: crop_fixed(
                        grid, height, width, anchor
                    ),
                    1,
                )
            )

    ratios = []
    for pair in train_pairs:
        source_height = len(pair["input"])
        source_width = len(pair["input"][0])
        target_height = len(pair["output"])
        target_width = len(pair["output"][0])
        if target_height % source_height or target_width % source_width:
            ratios = []
            break
        ratios.append((target_height // source_height, target_width // source_width))
    if ratios and len(set(ratios)) == 1:
        row_ratio, col_ratio = ratios[0]
        if row_ratio > 1 or col_ratio > 1:
            candidates.extend(
                [
                    Candidate(
                        "tile_plain",
                        lambda grid, rr=row_ratio, cr=col_ratio: tile_plain(grid, rr, cr),
                        1,
                    ),
                    Candidate(
                        "tile_mirror",
                        lambda grid, rr=row_ratio, cr=col_ratio: tile_mirror(grid, rr, cr),
                        2,
                    ),
                    Candidate(
                        "scale_nearest",
                        lambda grid, rr=row_ratio, cr=col_ratio: scale_nearest(grid, rr, cr),
                        2,
                    ),
                ]
            )

        if row_ratio > 1 or col_ratio > 1:
            candidates.append(
                Candidate(
                    "downsample_uniform",
                    lambda grid, rr=row_ratio, cr=col_ratio: downsample_uniform(grid, rr, cr),
                    4,
                )
            )

    if len(target_shapes := {(len(pair["output"]), len(pair["output"][0])) for pair in train_pairs}) == 1:
        target_height, target_width = target_shapes.pop()
        most_common = Counter(
            value for output in outputs for row in output for value in row
        ).most_common(1)[0][0]
        candidates.append(
            Candidate(
                "constant_fill",
                lambda grid, height=target_height, width=target_width, value=most_common: [
                    [value] * width for _ in range(height)
                ],
                8,
            )
        )

    ranked = []
    for candidate in candidates:
        predictions = []
        valid = True
        for pair in train_pairs:
            try:
                prediction = candidate.rule(pair["input"])
            except (IndexError, ValueError):
                prediction = None
            if prediction is None:
                valid = False
                break
            predictions.append(prediction)
        if not valid:
            continue
        exact = sum(prediction == pair["output"] for prediction, pair in zip(predictions, train_pairs))
        error = sum(pixel_distance(prediction, pair["output"]) for prediction, pair in zip(predictions, train_pairs))
        ranked.append(((exact, -error, -candidate.priority), candidate))
    ranked.sort(reverse=True, key=lambda item: item[0])
    return ranked


def unique_grids(grids: Iterable[Grid], minimum: int = 2) -> list[Grid]:
    result: list[Grid] = []
    seen: set[tuple[tuple[int, ...], ...]] = set()
    for grid in grids:
        key = tuple(tuple(row) for row in grid)
        if key not in seen:
            seen.add(key)
            result.append(grid)
    return result[:minimum]


def fallback_grid(train_pairs: Sequence[dict[str, Grid]], test_input: Grid, attempt: int) -> Grid:
    """Return a shape-aware deterministic guess when no fitted rule exists."""
    target_shapes = Counter(
        (len(pair["output"]), len(pair["output"][0])) for pair in train_pairs
    )
    height, width = target_shapes.most_common(1)[0][0]
    if attempt == 0:
        return crop_fixed(test_input, height, width, "top_left") or test_input
    if attempt == 1:
        return crop_fixed(test_input, height, width, "center") or flip_vertical(test_input)
    return test_input


def solve_task(task: dict[str, list[dict[str, Grid]]]) -> list[dict[str, Grid]]:
    ranked = fit_candidates(task["train"])
    exact_rules = [candidate for (exact, _, _), candidate in ranked if exact == len(task["train"])]
    rules = exact_rules or [candidate for _, candidate in ranked]
    predictions: list[dict[str, Grid]] = []
    for test_item in task["test"]:
        test_input = test_item["input"]
        output_candidates: list[Grid] = []
        for rule in rules:
            try:
                candidate = rule.rule(test_input)
            except (IndexError, ValueError):
                candidate = None
            if candidate is not None:
                output_candidates.append(candidate)
            if len(unique_grids(output_candidates)) >= 2:
                break
        unique = unique_grids(output_candidates)
        for fallback_index in range(4):
            if len(unique) >= 2:
                break
            unique.append(fallback_grid(task["train"], test_input, fallback_index))
            unique = unique_grids(unique)
        if len(unique) < 2:
            unique = unique_grids([*unique, [[0]]])
        if len(unique) < 2:
            unique.append([[1]])
        predictions.append({"attempt_1": unique[0], "attempt_2": unique[1]})
    return predictions


def solve_split(challenges_path: Path) -> dict[str, list[dict[str, Grid]]]:
    challenges = json.loads(challenges_path.read_text(encoding="utf-8"))
    return {task_id: solve_task(task) for task_id, task in challenges.items()}


def evaluate(
    predictions: dict[str, list[dict[str, Grid]]],
    solutions: dict[str, list[Grid]],
) -> tuple[int, int]:
    correct = 0
    total = 0
    for task_id, expected_outputs in solutions.items():
        attempts = predictions[task_id]
        for prediction, expected in zip(attempts, expected_outputs):
            total += 1
            if prediction["attempt_1"] == expected or prediction["attempt_2"] == expected:
                correct += 1
    return correct, total


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("evaluation", "test"), default="evaluation")
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path(__file__).resolve().parents[1]
    challenge_path = root / "input" / f"arc-agi_{args.split}_challenges.json"
    predictions = solve_split(challenge_path)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(predictions, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(predictions)} tasks to {args.output}")
    if args.split == "evaluation":
        solution_path = root / "input" / "arc-agi_evaluation_solutions.json"
        solutions = json.loads(solution_path.read_text(encoding="utf-8"))
        correct, total = evaluate(predictions, solutions)
        print(f"Evaluation exact-match outputs: {correct}/{total} ({correct / total:.4f})")


if __name__ == "__main__":
    main()
