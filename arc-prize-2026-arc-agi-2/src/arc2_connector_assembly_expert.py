"""Task-agnostic connector assembly expert for ARC-AGI-2.

The rule family reconstructs a single rigid assembly from several disconnected
objects. Every object contains cells of a shared connector color. In the
assembled output, each connector cell overlaps exactly one connector cell from
another object, while non-connector cells never overlap.

The unique object with the largest solid non-connector rectangle is fixed in
place. The remaining objects are assembled around it by a bounded
constraint search. The expert is admitted only when every demonstration has
exactly one such assembly and that assembly equals the demonstrated output.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Iterable

Grid = list[list[int]]


@dataclass(frozen=True)
class Piece:
    cells: tuple[tuple[int, int, int], ...]
    top: int
    bottom: int
    left: int
    right: int


def _background(grid: Grid) -> int:
    counts = Counter(value for row in grid for value in row)
    return min(counts, key=lambda value: (-counts[value], value))


def _pieces(grid: Grid, background: int) -> list[Piece]:
    height = len(grid)
    width = len(grid[0])
    seen: set[tuple[int, int]] = set()
    pieces: list[Piece] = []
    for row in range(height):
        for column in range(width):
            if grid[row][column] == background or (row, column) in seen:
                continue
            stack = [(row, column)]
            seen.add((row, column))
            points: list[tuple[int, int, int]] = []
            while stack:
                y, x = stack.pop()
                points.append((y, x, grid[y][x]))
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dy == 0 and dx == 0:
                            continue
                        ny, nx = y + dy, x + dx
                        if (
                            0 <= ny < height
                            and 0 <= nx < width
                            and (ny, nx) not in seen
                            and grid[ny][nx] != background
                        ):
                            seen.add((ny, nx))
                            stack.append((ny, nx))
            top = min(y for y, _, _ in points)
            bottom = max(y for y, _, _ in points)
            left = min(x for _, x, _ in points)
            right = max(x for _, x, _ in points)
            pieces.append(
                Piece(
                    cells=tuple(
                        sorted((y - top, x - left, value) for y, x, value in points)
                    ),
                    top=top,
                    bottom=bottom,
                    left=left,
                    right=right,
                )
            )
    return pieces


def _largest_solid_rectangle(piece: Piece, connector: int) -> int:
    best = 0
    for color in {value for _, _, value in piece.cells if value != connector}:
        points = {
            (row, column)
            for row, column, value in piece.cells
            if value == color
        }
        rows = sorted({row for row, _ in points})
        columns = sorted({column for _, column in points})
        for first_row_index, top in enumerate(rows):
            for bottom in rows[first_row_index:]:
                for first_column_index, left in enumerate(columns):
                    for right in columns[first_column_index:]:
                        area = (bottom - top + 1) * (right - left + 1)
                        if area <= best:
                            continue
                        if all(
                            (row, column) in points
                            for row in range(top, bottom + 1)
                            for column in range(left, right + 1)
                        ):
                            best = area
    return best


def _render(
    board: dict[tuple[int, int], int],
    height: int,
    width: int,
    background: int,
) -> Grid:
    grid = [[background] * width for _ in range(height)]
    for (row, column), value in board.items():
        grid[row][column] = value
    return grid


def _unique_assembly(
    grid: Grid,
    connector: int,
    *,
    max_nodes: int = 200_000,
) -> tuple[Grid | None, dict]:
    height = len(grid)
    width = len(grid[0])
    background = _background(grid)
    pieces = _pieces(grid, background)
    if len(pieces) < 3:
        return None, {"status": "abstain", "reason": "too few pieces"}
    if any(
        not any(value == connector for _, _, value in piece.cells)
        for piece in pieces
    ):
        return None, {"status": "abstain", "reason": "connector missing"}

    scores = [
        _largest_solid_rectangle(piece, connector)
        for piece in pieces
    ]
    maximum = max(scores)
    anchors = [index for index, score in enumerate(scores) if score == maximum]
    if maximum <= 0 or len(anchors) != 1:
        return None, {
            "status": "abstain",
            "reason": "anchor not unique",
            "anchor_scores": scores,
        }
    anchor = anchors[0]
    anchor_piece = pieces[anchor]
    board = {
        (row + anchor_piece.top, column + anchor_piece.left): value
        for row, column, value in anchor_piece.cells
    }
    connector_counts = Counter(
        (row + anchor_piece.top, column + anchor_piece.left)
        for row, column, value in anchor_piece.cells
        if value == connector
    )
    positions = {anchor: (anchor_piece.top, anchor_piece.left)}
    total_connectors = sum(
        value == connector
        for piece in pieces
        for _, _, value in piece.cells
    )
    results: list[tuple[Grid, dict[tuple[int, int], tuple[int, int]]]] = []
    nodes = 0
    memo: set[tuple] = set()

    def state_key() -> tuple:
        return (
            tuple(sorted(positions.items())),
            tuple(sorted(board.items())),
            tuple(sorted(connector_counts.items())),
        )

    def placements_for_port(
        port: tuple[int, int],
    ) -> list[tuple[int, int, int, dict, Counter]]:
        placed = set(positions)
        placements: list[
            tuple[int, int, int, dict, Counter]
        ] = []
        seen_boards: set[tuple] = set()
        for piece_index, piece in enumerate(pieces):
            if piece_index in placed:
                continue
            for row, column, value in piece.cells:
                if value != connector:
                    continue
                origin_y = port[0] - row
                origin_x = port[1] - column
                next_board = dict(board)
                next_counts = Counter(connector_counts)
                overlap = 0
                valid = True
                for y, x, cell in piece.cells:
                    ny, nx = y + origin_y, x + origin_x
                    if not (0 <= ny < height and 0 <= nx < width):
                        valid = False
                        break
                    if (ny, nx) in board:
                        if cell != connector or board[(ny, nx)] != connector:
                            valid = False
                            break
                        overlap += 1
                    if cell == connector:
                        next_counts[(ny, nx)] += 1
                        if next_counts[(ny, nx)] > 2:
                            valid = False
                            break
                if not valid or overlap == 0:
                    continue
                for y, x, cell in piece.cells:
                    next_board.setdefault((y + origin_y, x + origin_x), cell)
                board_key = tuple(sorted(next_board.items()))
                if board_key in seen_boards:
                    continue
                seen_boards.add(board_key)
                distance = abs(origin_y - piece.top) + abs(origin_x - piece.left)
                placements.append(
                    (
                        distance,
                        piece_index,
                        origin_y,
                        origin_x,
                        next_board,
                        next_counts,
                    )
                )
        return sorted(
            placements,
            key=lambda item: (item[1], item[0], item[2], item[3]),
        )

    def search() -> None:
        nonlocal nodes
        nodes += 1
        if nodes > max_nodes or len(results) >= 2:
            return
        key = state_key()
        if key in memo:
            return
        memo.add(key)
        if len(positions) == len(pieces):
            if (
                sum(connector_counts.values()) == total_connectors
                and all(count == 2 for count in connector_counts.values())
            ):
                results.append(
                    (
                        _render(board, height, width, background),
                        dict(positions),
                    )
                )
            return

        best: list[tuple[int, int, int, dict, Counter]] | None = None
        unpaired_ports: list[tuple[int, tuple[int, int]]] = []
        for piece_index in sorted(positions):
            origin_y, origin_x = positions[piece_index]
            for row, column, value in pieces[piece_index].cells:
                if value != connector:
                    continue
                port = (row + origin_y, column + origin_x)
                if connector_counts[port] == 1:
                    unpaired_ports.append((piece_index, port))
        for _, port in unpaired_ports:
            placements = placements_for_port(port)
            if placements and (best is None or len(placements) < len(best)):
                best = placements
                if len(best) == 1:
                    break
        if not best:
            return
        for (
            distance,
            piece_index,
            origin_y,
            origin_x,
            next_board,
            next_counts,
        ) in best:
            del distance
            previous_board = board.copy()
            previous_counts = connector_counts.copy()
            positions[piece_index] = (origin_y, origin_x)
            board.clear()
            board.update(next_board)
            connector_counts.clear()
            connector_counts.update(next_counts)
            search()
            positions.pop(piece_index)
            board.clear()
            board.update(previous_board)
            connector_counts.clear()
            connector_counts.update(previous_counts)
            if len(results) >= 2 or nodes > max_nodes:
                return

    search()
    diagnostics = {
        "status": "searched",
        "pieces": len(pieces),
        "connector": connector,
        "anchor": anchor,
        "anchor_scores": scores,
        "solutions": len(results),
        "nodes": nodes,
        "exhausted": nodes <= max_nodes,
    }
    if nodes > max_nodes or len(results) != 1:
        diagnostics["status"] = (
            "abstain_search_limit"
            if nodes > max_nodes
            else "abstain_not_unique"
        )
        return None, diagnostics
    diagnostics["status"] = "unique"
    return results[0][0], diagnostics


def _connector_candidates(train_pairs: Iterable[dict]) -> list[int]:
    candidates: set[int] | None = None
    for pair in train_pairs:
        grid = pair["input"]
        background = _background(grid)
        pieces = _pieces(grid, background)
        if len(pieces) < 3:
            return []
        common = set(range(10)) - {background}
        for piece in pieces:
            common &= {value for _, _, value in piece.cells}
        candidates = common if candidates is None else candidates & common
    return sorted(candidates or ())


def expert_guess(
    train_pairs: list[dict],
    test_input: Grid,
) -> tuple[Grid | None, dict]:
    """Return one unique connector assembly, or abstain."""
    attempts = []
    candidates: dict[str, tuple[Grid, dict]] = {}
    for connector in _connector_candidates(train_pairs):
        train_ok = True
        train_diagnostics = []
        for pair in train_pairs:
            assembled, diagnostics = _unique_assembly(
                pair["input"],
                connector,
            )
            train_diagnostics.append(diagnostics)
            if assembled != pair["output"]:
                train_ok = False
                break
        if not train_ok:
            continue
        assembled, diagnostics = _unique_assembly(test_input, connector)
        attempts.append(
            {
                "connector": connector,
                "train": train_diagnostics,
                "test": diagnostics,
            }
        )
        if assembled is not None:
            candidates[repr(assembled)] = (assembled, attempts[-1])
    if len(candidates) == 1:
        assembled, selected = next(iter(candidates.values()))
        return assembled, {
            "status": "confident",
            "expert": "connector_assembly",
            "selected": selected,
            "attempts": attempts,
            "candidate_count": 1,
        }
    if candidates:
        return None, {
            "status": "abstain",
            "reason": "multiple connector colors disagree",
            "attempts": attempts,
            "candidate_count": len(candidates),
        }
    return None, {
        "status": "abstain",
        "reason": "no unique demonstration-exact connector assembly",
        "attempts": attempts,
    }
