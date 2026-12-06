"""Audit P3 connected-component click hints on public route checkpoints."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from src.audit_arc3_click_tolerance import _load_groups


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CLICK_DATA = (
    ROOT / "datasets" / "arc3_public_click_counterfactual_v1" / "games"
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_P3_PERCEPTION_HINT_AUDIT.json"
HINT_TOP_K = 8


def _components(
    grid: list[list[str]],
) -> list[dict[str, Any]]:
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    seen = [[False] * cols for _ in range(rows)]
    components: list[dict[str, Any]] = []
    for row in range(rows):
        for col in range(cols):
            if seen[row][col]:
                continue
            char = grid[row][col]
            stack = [(row, col)]
            seen[row][col] = True
            cells = []
            while stack:
                current_row, current_col = stack.pop()
                cells.append((current_row, current_col))
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nr, nc = current_row + dr, current_col + dc
                    if (
                        0 <= nr < rows
                        and 0 <= nc < cols
                        and not seen[nr][nc]
                        and grid[nr][nc] == char
                    ):
                        seen[nr][nc] = True
                        stack.append((nr, nc))
            components.append({"char": char, "cells": cells})
    return components


def _medoid(cells: list[tuple[int, int]]) -> tuple[int, int]:
    centroid_row = sum(row for row, _ in cells) / len(cells)
    centroid_col = sum(col for _, col in cells) / len(cells)
    return min(
        cells,
        key=lambda cell: (
            (cell[0] - centroid_row) ** 2
            + (cell[1] - centroid_col) ** 2
        ),
    )


def hint_points(board_ascii: str, *, top_k: int = HINT_TOP_K) -> dict[str, Any]:
    grid = [list(row) for row in board_ascii.splitlines() if row]
    if not grid:
        return {"points": [], "hud_thin_edge_strips": 0}
    components = _components(grid)
    # This intentionally mirrors P3: background is the color with the largest
    # total pixel count, not the largest component.
    area_by_char: Counter[str] = Counter()
    for component in components:
        area_by_char[component["char"]] += len(component["cells"])
    background = max(area_by_char, key=area_by_char.get)

    rows = len(grid)
    cols = len(grid[0])
    hud = 0
    candidates: list[tuple[int, int, int]] = []
    for component in components:
        cells = component["cells"]
        size = len(cells)
        component_rows = [row for row, _ in cells]
        component_cols = [col for _, col in cells]
        min_row, max_row = min(component_rows), max(component_rows)
        min_col, max_col = min(component_cols), max(component_cols)
        height = max_row - min_row + 1
        width = max_col - min_col + 1
        touches_border = (
            min_row == 0
            or min_col == 0
            or max_row == rows - 1
            or max_col == cols - 1
        )
        if (
            touches_border
            and (height <= 2 or width <= 2)
            and max(height, width) >= 12
        ):
            hud += 1
            continue
        if component["char"] == background and size > 400:
            continue
        if size > 800:
            continue
        row, col = _medoid(cells)
        candidates.append((row, col, size))
    candidates.sort(key=lambda item: -item[2])
    shown = candidates[:top_k]
    return {
        "points": [(row, col) for row, col, _ in shown],
        "candidate_count": len(candidates),
        "hud_thin_edge_strips": hud,
    }


def build_report(
    click_data: Path = DEFAULT_CLICK_DATA,
    *,
    top_k: int = HINT_TOP_K,
) -> dict[str, Any]:
    by_game = _load_groups(click_data.resolve())
    totals = {
        "states": 0,
        "hint_present": 0,
        "exact": 0,
        "within_1": 0,
        "within_2": 0,
        "candidate_count": 0,
    }
    per_game = {}
    for game, items in sorted(by_game.items()):
        stats = {
            "states": 0,
            "hint_present": 0,
            "exact": 0,
            "within_1": 0,
            "within_2": 0,
            "candidate_count": 0,
        }
        for records, coordinate in items:
            board_ascii = str(records[0]["board_ascii"])
            hint = hint_points(board_ascii, top_k=top_k)
            points = hint["points"]
            distances = [
                abs(row - coordinate[0]) + abs(col - coordinate[1])
                for row, col in points
            ]
            minimum = min(distances) if distances else None
            stats["states"] += 1
            stats["candidate_count"] += len(points)
            if points:
                stats["hint_present"] += 1
            if minimum == 0:
                stats["exact"] += 1
            if minimum is not None and minimum <= 1:
                stats["within_1"] += 1
            if minimum is not None and minimum <= 2:
                stats["within_2"] += 1
        for key, value in stats.items():
            totals[key] += value
        states = max(1, stats["states"])
        per_game[game] = {
            **stats,
            "exact_rate": stats["exact"] / states,
            "within_1_rate": stats["within_1"] / states,
            "within_2_rate": stats["within_2"] / states,
            "mean_candidates": stats["candidate_count"] / states,
        }
    states = max(1, totals["states"])
    summary = {
        **totals,
        "exact_rate": totals["exact"] / states,
        "within_1_rate": totals["within_1"] / states,
        "within_2_rate": totals["within_2"] / states,
        "mean_candidates": totals["candidate_count"] / states,
    }
    return {
        "schema_version": 1,
        "click_data": str(click_data.resolve()),
        "top_k": top_k,
        "games": len(by_game),
        "summary": summary,
        "per_game": per_game,
        "claim_boundary": (
            "Deterministic P3 connected-component hint coverage on public "
            "success-route click checkpoints. This is candidate recall, not "
            "complete-game score evidence."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--click-data", type=Path, default=DEFAULT_CLICK_DATA)
    parser.add_argument("--top-k", type=int, default=HINT_TOP_K)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_report(args.click_data, top_k=max(1, args.top_k))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
