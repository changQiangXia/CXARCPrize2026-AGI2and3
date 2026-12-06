"""Game-held-out audit of an honest control/click candidate ranker.

The click counterfactual dataset deliberately contains the route-next click so
that every route click receives a one-step effect label. Using that record as
a runtime candidate leaks the future action through candidate recall and order.
This audit keeps only non-border component centers and never exposes candidate
order, game identity, or the future action to the model.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


CONTROL_DATA = ROOT / "datasets" / "arc3_public_counterfactual_v1" / "games"
CLICK_DATA = (
    ROOT / "datasets" / "arc3_public_click_counterfactual_v1" / "games"
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_UNIFIED_CANDIDATE_RANKER.json"
CONTROLS = ("UP", "DOWN", "LEFT", "RIGHT", "INTERACT")
ACTION_IDS = {name: index + 1 for index, name in enumerate(CONTROLS)}
OPPOSITE = {1: 2, 2: 1, 3: 4, 4: 3}
COLOR_CHARS = "WwgGcBMPRbSYOrNp"
MOUSE_RE = re.compile(
    r"^MOUSE\(\s*(?:ROW\s*=\s*)?(-?\d+)\s*,\s*"
    r"(?:COL\s*=\s*)?(-?\d+)\s*\)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Candidate:
    kind: str
    action: str
    row: int | None
    col: int | None
    features: tuple[float, ...]
    component_features: tuple[float, ...] = ()


@dataclass(frozen=True)
class CandidateGroup:
    game: str
    split: str
    state_hash: str
    candidates: tuple[Candidate, ...]
    positive_index: int
    baseline_index: int
    actual_action: str


def _mouse_coordinate(value: Any) -> tuple[int, int] | None:
    match = MOUSE_RE.fullmatch(str(value or "").strip())
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def _records(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def load_groups(
    control_dir: Path = CONTROL_DATA,
    click_dir: Path = CLICK_DATA,
) -> tuple[list[CandidateGroup], dict[str, Any]]:
    controls: dict[
        tuple[str, int, int, str], list[dict[str, Any]]
    ] = defaultdict(list)
    clicks: dict[
        tuple[str, int, int, str], list[dict[str, Any]]
    ] = defaultdict(list)
    for path in sorted(control_dir.glob("*.jsonl")):
        for record in _records(path):
            key = (
                str(record["game"]),
                int(record["level"]),
                int(record["checkpoint_offset"]),
                str(record["state_hash_full"]),
            )
            controls[key].append(record)
    for path in sorted(click_dir.glob("*.jsonl")):
        for record in _records(path):
            key = (
                str(record["game"]),
                int(record["level"]),
                int(record["checkpoint_offset"]),
                str(record["state_hash_full"]),
            )
            clicks[key].append(record)

    groups: list[CandidateGroup] = []
    audit: dict[str, Any] = {
        "source_groups": len(set(controls) | set(clicks)),
        "excluded_actual_click_not_component_center": 0,
        "excluded_missing_control_positive": 0,
        "excluded_too_few_candidates": 0,
        "control_checkpoints": 0,
        "click_center_checkpoints": 0,
    }
    for key in sorted(set(controls) | set(clicks)):
        game, level, offset, state_hash = key
        del level, offset
        source_records = controls.get(key, []) + clicks.get(key, [])
        if not source_records:
            continue
        first = source_records[0]
        actual = str(first.get("actual_next_action") or "")
        actual_click = _mouse_coordinate(actual)
        if not actual:
            continue

        candidates: list[Candidate] = []
        seen_controls: set[str] = set()
        for record in controls.get(key, []):
            action = str(record.get("action") or "")
            if (
                record.get("probe_error")
                or action not in CONTROLS
                or action in seen_controls
            ):
                continue
            seen_controls.add(action)
            candidates.append(
                Candidate(
                    kind="control",
                    action=action,
                    row=None,
                    col=None,
                    features=(),
                )
            )

        click_candidates = _component_center_candidates(
            str(first["board_ascii"]),
            [
                str(value)
                for value in (first.get("recent_actions") or [])
            ],
        )
        candidates.extend(click_candidates)
        seen_clicks = {
            (int(candidate.row or 0), int(candidate.col or 0))
            for candidate in click_candidates
        }

        if actual_click is not None and actual_click in seen_clicks:
            audit["click_center_checkpoints"] += 1
        elif actual_click is not None:
            audit["excluded_actual_click_not_component_center"] += 1
            continue
        elif actual not in seen_controls:
            audit["excluded_missing_control_positive"] += 1
            continue
        if actual_click is None:
            audit["control_checkpoints"] += 1
        if len(candidates) < 2:
            audit["excluded_too_few_candidates"] += 1
            continue

        candidates.sort(
            key=lambda item: (
                0,
                ACTION_IDS[item.action],
            )
            if item.kind == "control"
            else (
                1,
                int(item.row or 0),
                int(item.col or 0),
            )
        )
        recent = [
            str(value)
            for value in (first.get("recent_actions") or [])
        ]
        last = recent[-1] if recent else ""
        board = _board_features(str(first["board_ascii"]))
        baseline_index = _baseline_index(candidates, last)
        enriched = tuple(
            _candidate_features(candidate, recent, board)
            for candidate in candidates
        )
        candidates = [
            Candidate(
                kind=candidate.kind,
                action=candidate.action,
                row=candidate.row,
                col=candidate.col,
                features=features,
                component_features=candidate.component_features,
            )
            for candidate, features in zip(candidates, enriched)
        ]
        if actual_click is None:
            positive_index = next(
                index
                for index, candidate in enumerate(candidates)
                if candidate.kind == "control"
                and candidate.action == actual
            )
        else:
            positive_index = next(
                index
                for index, candidate in enumerate(candidates)
                if candidate.kind == "click"
                and (candidate.row, candidate.col) == actual_click
            )
        groups.append(
            CandidateGroup(
                game=game,
                split=str(first["split"]),
                state_hash=state_hash,
                candidates=tuple(candidates),
                positive_index=positive_index,
                baseline_index=baseline_index,
                actual_action=actual,
            )
        )
    audit.update(
        {
            "accepted_groups": len(groups),
            "accepted_games": len({group.game for group in groups}),
            "accepted_candidates": sum(
                len(group.candidates) for group in groups
            ),
            "control_actual": sum(
                _mouse_coordinate(group.actual_action) is None
                for group in groups
            ),
            "click_actual": sum(
                _mouse_coordinate(group.actual_action) is not None
                for group in groups
            ),
            "baseline_top1": _top1(groups, [group.baseline_index for group in groups]),
            "candidate_source_policy": (
                "non-border component centers regenerated from the visible "
                "board; route coordinates are labels, not runtime candidates"
            ),
        }
    )
    return groups, audit


def _components(
    board: np.ndarray,
    *,
    border: int = 2,
    limit: int = 32,
) -> list[dict[str, Any]]:
    if board.ndim != 2 or not board.size:
        return []
    height, width = board.shape
    counts = Counter(int(value) for value in board.flat)
    background = counts.most_common(1)[0][0]
    seen = np.zeros(board.shape, dtype=bool)
    result = []
    for row in range(height):
        for col in range(width):
            if seen[row, col] or int(board[row, col]) == background:
                continue
            color = int(board[row, col])
            queue = deque([(row, col)])
            seen[row, col] = True
            cells: set[tuple[int, int]] = set()
            while queue:
                current_row, current_col = queue.popleft()
                cells.add((current_row, current_col))
                for next_row, next_col in (
                    (current_row - 1, current_col),
                    (current_row + 1, current_col),
                    (current_row, current_col - 1),
                    (current_row, current_col + 1),
                ):
                    if (
                        next_row < 0
                        or next_row >= height
                        or next_col < 0
                        or next_col >= width
                        or seen[next_row, next_col]
                        or int(board[next_row, next_col]) != color
                    ):
                        continue
                    seen[next_row, next_col] = True
                    queue.append((next_row, next_col))
            rows = [item[0] for item in cells]
            cols = [item[1] for item in cells]
            min_row, max_row = min(rows), max(rows)
            min_col, max_col = min(cols), max(cols)
            result.append(
                {
                    "color": color,
                    "cells": frozenset(cells),
                    "area": len(cells),
                    "center": (
                        round(sum(rows) / len(rows)),
                        round(sum(cols) / len(cols)),
                    ),
                    "height": max_row - min_row + 1,
                    "width": max_col - min_col + 1,
                    "border_touch": (
                        min_row < border
                        or min_col < border
                        or max_row >= height - border
                        or max_col >= width - border
                    ),
                }
            )
    result.sort(key=lambda item: (-item["area"], item["center"]))
    return result[:limit]


def _component_center_candidates(
    board_text: str,
    recent: list[str],
) -> list[Candidate]:
    board = _board_array(board_text)
    components = _components(board)
    height, width = board.shape
    click_count = sum(
        str(value).upper().startswith("MOUSE") for value in recent
    )
    candidates = []
    seen = set()
    for component in components:
        if component["border_touch"]:
            continue
        row, col = component["center"]
        if (row, col) in seen:
            continue
        seen.add((row, col))
        containing = next(
            (
                item
                for item in components
                if (row, col) in item["cells"]
            ),
            component,
        )
        area = int(containing["area"])
        color = int(containing["color"])
        center_row, center_col = containing["center"]
        nearest = min(
            (
                abs(item["center"][0] - row)
                + abs(item["center"][1] - col)
                for item in components
                if item is not containing
            ),
            default=height + width,
        )
        aligned = sum(
            item["center"][0] == row or item["center"][1] == col
            for item in components
            if item is not containing
        )
        candidates.append(
            Candidate(
                kind="click",
                action=f"MOUSE(row={row},col={col})",
                row=row,
                col=col,
                features=(),
                component_features=(
                    float(aligned) / 10.0,
                    area / max(1, height * width),
                    float(containing["width"])
                    / max(1, int(containing["height"])),
                    float(len(components)) / 24.0,
                    float(containing["height"]) / 64.0,
                    float(containing["width"]) / 64.0,
                    (
                        abs(center_row - row) / max(1, height)
                        + abs(center_col - col) / max(1, width)
                    ),
                    nearest / max(1, height + width),
                    center_row / max(1, height - 1),
                    center_col / max(1, width - 1),
                    float(
                        sum(
                            item["color"] == color
                            for item in components
                        )
                    )
                    / 4096.0,
                    float(
                        sum(
                            item["area"] == area
                            for item in components
                        )
                    )
                    / 24.0,
                    float(click_count) / 16.0,
                ),
            )
        )
    return candidates


def _board_features(text: str) -> tuple[float, ...]:
    board = _board_array(text, empty_shape=(0, 0))
    if not board.size:
        return (0.0,) * 7
    values, counts = np.unique(board, return_counts=True)
    background = int(values[int(np.argmax(counts))])
    foreground = board != background
    interior = (
        foreground[2:-2, 2:-2]
        if board.shape[0] > 4 and board.shape[1] > 4
        else foreground
    )
    rr, cc = np.nonzero(interior)
    interior_colors = (
        {
            int(value)
            for value in board[2:-2, 2:-2].flat
            if int(value) != background
        }
        if board.shape[0] > 4
        else set()
    )
    return (
        float(interior.mean()) if interior.size else 0.0,
        float(len(values)) / 16.0,
        float(len(interior_colors)) / 16.0,
        float(np.std(rr) + np.std(cc)) / 64.0 if len(rr) else 0.0,
        float(background) / 16.0,
        float(board.shape[0]) / 64.0,
        float(board.shape[1]) / 64.0,
    )


def _board_array(
    text: str,
    *,
    empty_shape: tuple[int, int] = (64, 64),
) -> np.ndarray:
    rows = text.splitlines()
    if not rows:
        return np.zeros(empty_shape, dtype=np.int16)
    return np.asarray(
        [
            [
                int(char, 16) if char.upper() in "0123456789ABCDEF"
                else (
                    COLOR_CHARS.index(char)
                    if char in COLOR_CHARS
                    else 5
                )
                for char in row
            ]
            for row in rows
        ],
        dtype=np.int16,
    )


def _candidate_features(
    candidate: Candidate,
    recent: list[str],
    board: tuple[float, ...],
) -> tuple[float, ...]:
    last = recent[-1] if recent else ""
    recent4 = recent[-4:]
    recent8 = recent[-8:]
    if candidate.kind == "control":
        action_id = ACTION_IDS[candidate.action]
        one_hot = tuple(
            float(action_id == value) for value in range(1, 6)
        )
        click = (0.0,) * 14
        last_control = ACTION_IDS.get(last)
        last_control_id = last_control or 0
    else:
        action_id = 0
        one_hot = (0.0,) * 5
        click = (
            *candidate.component_features,
            float(candidate.action == last),
        )
        last_control_id = ACTION_IDS.get(last, 0)

    if candidate.kind == "control":
        last_click = _mouse_coordinate(last)
        row = candidate.row
        col = candidate.col
        if row is None or col is None or last_click is None:
            same_row_or_col = 0.0
            distance_to_last = 1.0
        else:
            same_row_or_col = float(
                row == last_click[0] or col == last_click[1]
            )
            distance_to_last = (
                abs(row - last_click[0]) + abs(col - last_click[1])
            ) / 128.0
        identical = float(candidate.action == last)
    else:
        last_click = _mouse_coordinate(last)
        row = int(candidate.row or 0)
        col = int(candidate.col or 0)
        if last_click is None:
            same_row_or_col = 0.0
            distance_to_last = 1.0
        else:
            same_row_or_col = float(
                row == last_click[0] or col == last_click[1]
            )
            distance_to_last = (
                abs(row - last_click[0]) + abs(col - last_click[1])
            ) / 128.0
        identical = float(candidate.action == last)

    recent_same = sum(value == candidate.action for value in recent8)
    control_interaction = (
        float(candidate.kind == "control") * float(v)
        for v in board
    )
    click_interaction = (
        float(candidate.kind == "click") * float(v)
        for v in board
    )
    return (
        float(candidate.kind == "control"),
        float(candidate.kind == "click"),
        *one_hot,
        *click,
        identical,
        float(
            candidate.kind == "control"
            and last_control_id
            and ACTION_IDS.get(candidate.action) == last_control_id
        ),
        float(
            candidate.kind == "control"
            and last_control_id in OPPOSITE
            and ACTION_IDS[candidate.action] == OPPOSITE[last_control_id]
        ),
        float(candidate.action in recent4),
        recent_same / 8.0,
        float(len(recent)) / 16.0,
        *board,
        *control_interaction,
        *click_interaction,
        same_row_or_col,
        distance_to_last,
    )


def _baseline_index(
    candidates: list[Candidate],
    last: str,
) -> int:
    exact = next(
        (
            index
            for index, candidate in enumerate(candidates)
            if candidate.action == last
        ),
        None,
    )
    if exact is not None:
        return exact
    last_click = _mouse_coordinate(last)
    if last_click is not None:
        clicks = [
            (
                abs(int(candidate.row or 0) - last_click[0])
                + abs(int(candidate.col or 0) - last_click[1]),
                index,
            )
            for index, candidate in enumerate(candidates)
            if candidate.kind == "click"
        ]
        if clicks:
            return min(clicks)[1]
    largest = None
    largest_area = -1.0
    for index, candidate in enumerate(candidates):
        if candidate.kind != "click":
            continue
        area = (
            float(candidate.component_features[1])
            if len(candidate.component_features) > 1
            else 0.0
        )
        if area > largest_area:
            largest = index
            largest_area = area
    if largest is not None:
        return largest
    return 0


def _top1(groups: list[CandidateGroup], indexes: list[int]) -> float:
    if not groups:
        return 0.0
    return float(
        np.mean(
            [
                index == group.positive_index
                for index, group in zip(indexes, groups)
            ]
        )
    )


def _matrix(groups: list[CandidateGroup]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rows = []
    labels = []
    sizes = []
    for group in groups:
        for index, candidate in enumerate(group.candidates):
            rows.append(candidate.features)
            labels.append(int(index == group.positive_index))
        sizes.append(len(group.candidates))
    return (
        np.asarray(rows, dtype=float),
        np.asarray(labels, dtype=int),
        np.asarray(sizes, dtype=int),
    )


def _model(name: str, seed: int):
    from sklearn.ensemble import (
        ExtraTreesClassifier,
        HistGradientBoostingClassifier,
    )
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    if name == "logistic":
        return make_pipeline(
            StandardScaler(),
            LogisticRegression(
                C=0.15,
                max_iter=3_000,
                class_weight="balanced",
            ),
        )
    if name == "extra_trees":
        return ExtraTreesClassifier(
            n_estimators=240,
            max_depth=12,
            min_samples_leaf=6,
            max_features=0.8,
            class_weight="balanced",
            random_state=seed,
            n_jobs=1,
        )
    if name == "hist_gradient_boosting":
        return HistGradientBoostingClassifier(
            max_iter=160,
            max_leaf_nodes=15,
            learning_rate=0.06,
            l2_regularization=2.0,
            min_samples_leaf=12,
            random_state=seed,
        )
    raise ValueError(f"unknown model: {name}")


def _fit_predict(
    model_name: str,
    seed: int,
    train: list[CandidateGroup],
    test: list[CandidateGroup],
) -> tuple[list[int], list[float]]:
    train_x, train_y, train_sizes = _matrix(train)
    test_x, _, test_sizes = _matrix(test)
    weights = np.concatenate(
        [np.full(size, 1.0 / size) for size in train_sizes]
    )
    model = _model(model_name, seed)
    if model_name == "logistic":
        model.fit(
            train_x,
            train_y,
            logisticregression__sample_weight=weights,
        )
    else:
        model.fit(train_x, train_y, sample_weight=weights)
    probabilities = model.predict_proba(test_x)
    positive_column = list(model.classes_).index(1)
    probabilities = np.asarray(
        probabilities[:, positive_column], dtype=float
    )
    predictions = []
    margins = []
    offset = 0
    for size in test_sizes:
        scores = probabilities[offset : offset + size]
        offset += size
        ordered = np.sort(scores)
        predictions.append(int(np.argmax(scores)))
        margins.append(
            float(ordered[-1] - ordered[-2])
            if len(ordered) > 1
            else 1.0
        )
    return predictions, margins


def _bootstrap_lower(
    per_game: dict[str, float],
    *,
    iterations: int = 5_000,
    seed: int = 20261025,
) -> float:
    values = np.asarray(list(per_game.values()), dtype=float)
    if not len(values):
        return 0.0
    rng = np.random.default_rng(seed)
    samples = rng.choice(
        values,
        size=(iterations, len(values)),
        replace=True,
    ).mean(axis=1)
    return float(np.quantile(samples, 0.025))


def _metrics(
    groups: list[CandidateGroup],
    predictions: list[int],
    margins: list[float],
) -> dict[str, Any]:
    model_hits = np.asarray(
        [
            prediction == group.positive_index
            for prediction, group in zip(predictions, groups)
        ],
        dtype=float,
    )
    baseline_hits = np.asarray(
        [
            group.baseline_index == group.positive_index
            for group in groups
        ],
        dtype=float,
    )
    by_game: dict[str, list[int]] = defaultdict(list)
    for index, group in enumerate(groups):
        by_game[group.game].append(index)
    game_delta: dict[str, float] = {}
    per_game = {}
    for game, indexes in sorted(by_game.items()):
        model = float(model_hits[indexes].mean())
        baseline = float(baseline_hits[indexes].mean())
        delta = model - baseline
        game_delta[game] = delta
        per_game[game] = {
            "samples": len(indexes),
            "model_top1": model,
            "baseline_top1": baseline,
            "delta": delta,
        }
    wins = sum(value > 1e-12 for value in game_delta.values())
    losses = sum(value < -1e-12 for value in game_delta.values())
    selective = {}
    for coverage in (0.1, 0.2, 0.3, 0.5, 1.0):
        disagreements = [
            index
            for index, (prediction, group) in enumerate(
                zip(predictions, groups)
            )
            if prediction != group.baseline_index
        ]
        disagreements.sort(key=lambda index: -margins[index])
        count = min(
            len(disagreements),
            int(round(coverage * len(groups))),
        )
        selected = disagreements[:count]
        hybrid = baseline_hits.copy()
        hybrid[selected] = model_hits[selected]
        old_hits = int(baseline_hits[selected].sum())
        new_hits = int(model_hits[selected].sum())
        selective[f"coverage_{int(coverage * 100)}"] = {
            "selected": len(selected),
            "model_hits": new_hits,
            "baseline_hits": old_hits,
            "hybrid_top1": float(hybrid.mean()),
            "exploratory_only": True,
        }
    return {
        "groups": len(groups),
        "model_top1": float(model_hits.mean()),
        "baseline_top1": float(baseline_hits.mean()),
        "delta": float(model_hits.mean() - baseline_hits.mean()),
        "mean_game_delta": float(statistics.mean(game_delta.values())),
        "game_bootstrap_lower": _bootstrap_lower(game_delta),
        "game_win_tie_loss": {
            "win": wins,
            "tie": len(game_delta) - wins - losses,
            "loss": losses,
        },
        "per_game": per_game,
        "selective_exploratory": selective,
    }


def evaluate(
    groups: list[CandidateGroup],
    *,
    seeds: tuple[int, ...] = (20261025, 20261026, 20261027),
) -> dict[str, Any]:
    from sklearn.model_selection import GroupKFold

    games = np.asarray([group.game for group in groups])
    splitter = GroupKFold(n_splits=5)
    folds = list(splitter.split(groups, groups=games))
    fixed_train = [
        group for group in groups if group.split == "train"
    ]
    fixed_test = [
        group for group in groups if group.split == "validation"
    ]
    report: dict[str, Any] = {"models": {}}
    for model_name in (
        "logistic",
        "extra_trees",
        "hist_gradient_boosting",
    ):
        runs = []
        model_seeds = (0,) if model_name == "logistic" else seeds
        for seed in model_seeds:
            fixed_predictions, fixed_margins = _fit_predict(
                model_name,
                int(seed),
                fixed_train,
                fixed_test,
            )
            fixed = _metrics(
                fixed_test,
                fixed_predictions,
                fixed_margins,
            )
            cv_groups = []
            cv_predictions = []
            cv_margins = []
            for fold, (train_indexes, test_indexes) in enumerate(folds):
                train = [groups[index] for index in train_indexes]
                test = [groups[index] for index in test_indexes]
                predictions, margins = _fit_predict(
                    model_name,
                    int(seed) + fold,
                    train,
                    test,
                )
                cv_groups.extend(test)
                cv_predictions.extend(predictions)
                cv_margins.extend(margins)
            cv = _metrics(cv_groups, cv_predictions, cv_margins)
            runs.append(
                {
                    "seed": int(seed),
                    "fixed_split": fixed,
                    "grouped_cv": cv,
                }
            )
        report["models"][model_name] = {
            "runs": runs,
            "median_cv_delta": float(
                np.median([run["grouped_cv"]["delta"] for run in runs])
            ),
            "all_cv_deltas": [
                run["grouped_cv"]["delta"] for run in runs
            ],
        }

    best = max(
        report["models"].items(),
        key=lambda item: item[1]["median_cv_delta"],
    )
    best_runs = best[1]["runs"]
    passes = [
        run
        for run in best_runs
        if run["grouped_cv"]["delta"] >= 0.03
        and run["grouped_cv"]["game_win_tie_loss"]["win"]
        > run["grouped_cv"]["game_win_tie_loss"]["loss"]
        and run["grouped_cv"]["game_bootstrap_lower"] > 0.0
        and run["fixed_split"]["delta"] > 0.0
    ]
    report.update(
        {
            "best_model": best[0],
            "decision": (
                "candidate_for_complete_game_test"
                if len(passes) == len(best_runs)
                else "reject_insufficient_robust_increment"
            ),
            "passing_runs": len(passes),
            "required_runs": len(best_runs),
        }
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--control-data", type=Path, default=CONTROL_DATA)
    parser.add_argument("--click-data", type=Path, default=CLICK_DATA)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=[20261025, 20261026, 20261027],
    )
    args = parser.parse_args()
    groups, audit = load_groups(
        args.control_data.resolve(),
        args.click_data.resolve(),
    )
    if not groups:
        raise RuntimeError("no eligible candidate groups")
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "task": "honest unified control/component-center candidate ranking",
        "audit": audit,
        "feature_boundary": (
            "No game ID, source ID, level index, future action, candidate "
            "order, oracle route click, hidden state, or absolute route action "
            "index. Component centers are runtime-generated from the board."
        ),
        **evaluate(groups, seeds=tuple(args.seeds)),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
