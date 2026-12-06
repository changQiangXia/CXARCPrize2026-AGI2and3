"""Game-disjoint object/relation ranker preflight for ARC3 controls."""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


DEFAULT_DATASET = (
    ROOT / "datasets" / "arc3_goal_preference_v1" / "records.jsonl"
)
COLOR_CHARS = "WwgGcBMPRbSYOrNp"
CONTROLS = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE", "INTERACT")
ACTION_INDEX = {name: index for index, name in enumerate(CONTROLS)}
OPPOSITE = {0: 1, 1: 0, 2: 3, 3: 2}
DIRECTION = {
    "UP": (-1, 0),
    "DOWN": (1, 0),
    "LEFT": (0, -1),
    "RIGHT": (0, 1),
}


@dataclass(frozen=True)
class ControlRecord:
    game: str
    board: np.ndarray
    chosen: int
    rejected: int
    last: int
    recent: tuple[int, ...]
    level: int
    split: str


def _board(text: str) -> np.ndarray:
    rows = text.splitlines()
    if len(rows) != 64 or any(len(row) != 64 for row in rows):
        raise ValueError("expected a 64x64 board")
    return np.asarray(
        [
            [
                COLOR_CHARS.index(char) if char in COLOR_CHARS else 5
                for char in row
            ]
            for row in rows
        ],
        dtype=np.int8,
    )


def _index(value: Any) -> int | None:
    return ACTION_INDEX.get(str(value or "").strip().upper())


def load_records(path: Path) -> list[ControlRecord]:
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item.get("kind") != "preference" or item.get("modality") != "control":
            continue
        chosen = _index(item.get("chosen_action"))
        rejected = _index(item.get("rejected_action"))
        if chosen is None or rejected is None or chosen == rejected:
            continue
        recent_values = [
            _index(value)
            for value in (item.get("recent_actions") or [])
        ]
        recent = tuple(value for value in recent_values if value is not None)
        last = recent[-1] if recent else -1
        records.append(
            ControlRecord(
                game=str(item.get("game") or item.get("game_id") or ""),
                board=_board(str(item.get("board_ascii") or "")),
                chosen=chosen,
                rejected=rejected,
                last=last,
                recent=recent,
                level=max(1, int(item.get("level") or 1)),
                split=str(item.get("split") or ""),
            )
        )
    return records


def _components(
    board: np.ndarray,
    *,
    border: int = 2,
) -> list[dict[str, Any]]:
    height, width = board.shape
    counts = Counter(int(value) for value in board.flat)
    background = counts.most_common(1)[0][0]
    seen = np.zeros(board.shape, dtype=bool)
    components = []
    for row in range(height):
        for col in range(width):
            if seen[row, col] or int(board[row, col]) == background:
                continue
            color = int(board[row, col])
            queue = [(row, col)]
            seen[row, col] = True
            cursor = 0
            cells: set[tuple[int, int]] = set()
            while cursor < len(queue):
                current_row, current_col = queue[cursor]
                cursor += 1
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
            shape_mask = tuple(
                sorted(
                    (item[0] - min_row, item[1] - min_col)
                    for item in cells
                )
            )
            components.append(
                {
                    "color": color,
                    "area": len(cells),
                    "bbox": (min_col, min_row, max_col + 1, max_row + 1),
                    "center": (
                        round(sum(rows) / len(rows)),
                        round(sum(cols) / len(cols)),
                    ),
                    "shape": shape_mask,
                    "signature": (color, shape_mask),
                    "border": (
                        min_row < border
                        or min_col < border
                        or max_row >= height - border
                        or max_col >= width - border
                    ),
                }
            )
    components.sort(key=lambda item: (-item["area"], item["center"]))
    return components[:24]


def _movement(
    before: np.ndarray,
    after: np.ndarray,
    action: int,
) -> list[tuple[tuple[Any, ...], tuple[int, int]]]:
    action_name = CONTROLS[action]
    direction = DIRECTION.get(action_name)
    if direction is None:
        return []
    expected_row, expected_col = direction
    matches = []
    after_components = _components(after)
    for left in _components(before):
        for right in after_components:
            if left["signature"] != right["signature"]:
                continue
            row_delta = right["center"][0] - left["center"][0]
            col_delta = right["center"][1] - left["center"][1]
            if not row_delta and not col_delta:
                continue
            if (
                (expected_row and row_delta * expected_row <= 0)
                or (expected_col and col_delta * expected_col <= 0)
            ):
                continue
            shifted = {
                (row + row_delta, col + col_delta)
                for row, col in left["shape"]
            }
            right_shape = {
                (row - right["bbox"][1], col - right["bbox"][0])
                for row, col in right["shape"]
            }
            if shifted != right_shape:
                continue
            matches.append((left["signature"], (row_delta, col_delta)))
    return matches


def _state_context(
    records: list[ControlRecord],
) -> list[dict[str, Any]]:
    contexts = []
    movement_support: Counter[tuple[Any, ...]] = Counter()
    action_support: Counter[int] = Counter()
    previous: ControlRecord | None = None
    for record in records:
        if previous is not None and record.recent:
            action = record.recent[-1]
            for signature, delta in _movement(
                previous.board,
                record.board,
                action,
            ):
                movement_support[signature] += 1
                action_support[action] += 1
        components = _components(record.board)
        active_signature = (
            movement_support.most_common(1)[0][0]
            if movement_support
            else (
                max(
                    (
                        item
                        for item in components
                        if not item["border"]
                    ),
                    key=lambda item: item["area"],
                    default=components[0] if components else None,
                ) or {}
            ).get("signature")
        )
        active = next(
            (
                item
                for item in components
                if item["signature"] == active_signature
            ),
            None,
        )
        if active is None:
            active = next(
                (item for item in components if not item["border"]),
                components[0] if components else None,
            )
        contexts.append(
            {
                "record": record,
                "components": components,
                "active": active,
                "movement_support": dict(movement_support),
                "action_support": dict(action_support),
            }
        )
        previous = record
    return contexts


def _directional_target_features(
    context: dict[str, Any],
    action: int,
) -> tuple[float, ...]:
    action_name = CONTROLS[action]
    direction = DIRECTION.get(action_name)
    components = context["components"]
    active = context["active"]
    if direction is None or active is None:
        return (0.0, 0.0, 0.0, 0.0)
    expected_row, expected_col = direction
    aligned = 0
    min_distance = 1.0
    nearest_distance = float("inf")
    same_color = 0
    for item in components:
        if item is active:
            continue
        row_delta = item["center"][0] - active["center"][0]
        col_delta = item["center"][1] - active["center"][1]
        if expected_row and row_delta * expected_row <= 0:
            continue
        if expected_col and col_delta * expected_col <= 0:
            continue
        distance = abs(row_delta) + abs(col_delta)
        aligned += 1
        nearest_distance = min(nearest_distance, distance)
        same_color += int(item["color"] == active["color"])
    if math.isfinite(nearest_distance):
        min_distance = min(1.0, nearest_distance / 64.0)
    return (
        aligned / 12.0,
        min_distance,
        same_color / 12.0,
        float(bool(aligned)),
    )


def candidate_vectors(
    contexts: list[dict[str, Any]],
) -> tuple[np.ndarray, np.ndarray]:
    rows = []
    labels = []
    for context in contexts:
        record: ControlRecord = context["record"]
        components = context["components"]
        active = context["active"]
        active_area = active["area"] if active else 0
        active_color = active["color"] if active else -1
        recent4 = record.recent[-4:]
        recent8 = record.recent[-8:]
        recent16 = record.recent[-16:]
        for action in range(len(CONTROLS)):
            targets = _directional_target_features(context, action)
            rows.append(
                [
                    *[float(action == index) for index in range(6)],
                    float(record.last == action),
                    float(
                        record.last in OPPOSITE
                        and action == OPPOSITE[record.last]
                    ),
                    float(action in recent4),
                    recent8.count(action) / max(1, len(recent8)),
                    recent16.count(action) / max(1, len(recent16)),
                    context["action_support"].get(action, 0) / 8.0,
                    len(components) / 24.0,
                    sum(item["area"] for item in components) / 4096.0,
                    sum(item["border"] for item in components) / 24.0,
                    active_area / 4096.0,
                    float(action == 4 and active_color >= 0),
                    float(action == 5 and active_color >= 0),
                    *targets,
                    record.level / 5.0,
                    float(record.last < 0),
                ]
            )
        labels.extend([record.chosen] * len(CONTROLS))
    return np.asarray(rows, dtype=float), np.asarray(labels, dtype=int)


def _scores(model: Any, values: np.ndarray) -> np.ndarray:
    raw = np.asarray(model.predict_proba(values), dtype=float)
    result = np.zeros((len(values), len(CONTROLS)), dtype=float)
    for column, label in enumerate(model.classes_):
        result[:, int(label)] = raw[:, column]
    return result


def _metrics(
    contexts: list[dict[str, Any]],
    probabilities: np.ndarray,
) -> dict[str, Any]:
    probability_rows = probabilities.reshape(len(contexts), 6, 6)
    top1 = 0
    pairwise = 0
    repeat_top1 = 0
    repeat_pairwise = 0
    rows = []
    for index, context in enumerate(contexts):
        record: ControlRecord = context["record"]
        scores = probability_rows[index, :, :].diagonal()
        prediction = int(np.argmax(scores))
        repeated = record.last if record.last >= 0 else -1
        top1 += int(prediction == record.chosen)
        pairwise += int(scores[record.chosen] > scores[record.rejected])
        repeat_top1 += int(repeated == record.chosen)
        repeat_pairwise += int(
            scores[record.chosen] > scores[record.rejected]
            and record.last == record.chosen
        )
        rows.append(
            {
                "game": record.game,
                "chosen": CONTROLS[record.chosen],
                "rejected": CONTROLS[record.rejected],
                "prediction": CONTROLS[prediction],
                "repeat": (
                    CONTROLS[record.last] if record.last >= 0 else None
                ),
            }
        )
    total = max(1, len(contexts))
    by_game: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_game[row["game"]].append(row)
    game_deltas = []
    wins = ties = losses = 0
    for game, game_rows in by_game.items():
        model_accuracy = np.mean(
            [row["prediction"] == row["chosen"] for row in game_rows]
        )
        baseline = np.mean(
            [
                row["repeat"] is not None and row["repeat"] == row["chosen"]
                for row in game_rows
            ]
        )
        delta = float(model_accuracy - baseline)
        game_deltas.append(delta)
        wins += int(delta > 0)
        ties += int(delta == 0)
        losses += int(delta < 0)
    return {
        "records": total,
        "top1_accuracy": top1 / total,
        "pairwise_accuracy": pairwise / total,
        "repeat_top1_accuracy": repeat_top1 / total,
        "repeat_pairwise_accuracy": repeat_pairwise / total,
        "mean_game_top1_delta": float(np.mean(game_deltas)),
        "game_win_tie_loss": {
            "win": wins,
            "tie": ties,
            "loss": losses,
        },
    }


def fit_and_predict(
    train_contexts: list[dict[str, Any]],
    test_contexts: list[dict[str, Any]],
    model_name: str,
) -> tuple[np.ndarray, np.ndarray]:
    train_x, train_y = candidate_vectors(train_contexts)
    test_x, _ = candidate_vectors(test_contexts)
    if model_name == "logistic":
        model = make_pipeline(
            StandardScaler(),
            LogisticRegression(
                C=0.25,
                max_iter=2_000,
                class_weight="balanced",
            ),
        )
    elif model_name == "extra_trees":
        model = ExtraTreesClassifier(
            n_estimators=160,
            max_depth=10,
            min_samples_leaf=8,
            max_features=0.8,
            class_weight="balanced",
            random_state=20261025,
            n_jobs=1,
        )
    else:
        raise ValueError(model_name)
    model.fit(train_x, train_y)
    return test_x, _scores(model, test_x)


def evaluate_fixed_split(
    contexts: list[dict[str, Any]],
    *,
    model_name: str,
) -> dict[str, Any]:
    train = [item for item in contexts if item["record"].split == "train"]
    test = [item for item in contexts if item["record"].split == "validation"]
    _, probabilities = fit_and_predict(train, test, model_name)
    return _metrics(test, probabilities)


def evaluate_game_cv(
    contexts: list[dict[str, Any]],
    *,
    model_name: str,
) -> dict[str, Any]:
    games = sorted({item["record"].game for item in contexts})
    all_test: list[dict[str, Any]] = []
    all_probabilities: list[np.ndarray] = []
    game_metrics = {}
    for game in games:
        train = [item for item in contexts if item["record"].game != game]
        test = [item for item in contexts if item["record"].game == game]
        if not test:
            continue
        _, probabilities = fit_and_predict(train, test, model_name)
        metric = _metrics(test, probabilities)
        game_metrics[game] = metric
        all_test.extend(test)
        all_probabilities.append(probabilities)
    summary = _metrics(
        all_test,
        np.vstack(all_probabilities),
    )
    return {
        "summary": summary,
        "per_game": game_metrics,
    }


def run(dataset: Path) -> dict[str, Any]:
    records = load_records(dataset)
    by_game: dict[str, list[ControlRecord]] = defaultdict(list)
    for record in records:
        by_game[record.game].append(record)
    contexts = []
    for game in sorted(by_game):
        contexts.extend(_state_context(by_game[game]))
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "records": len(contexts),
        "games": len(by_game),
        "features": (
            "action identity; recent/repeat/opposite frequency; successful "
            "action-effect support; border-safe component counts and areas; "
            "relative target alignment/distance; level; no game ID or absolute "
            "public-route coordinate"
        ),
        "claim_boundary": (
            "Successful-route next-action preflight only. No complete-game "
            "outcome improvement is established and no model is integrated."
        ),
        "models": {},
        "decision": None,
    }
    for model_name in ("logistic", "extra_trees"):
        report["models"][model_name] = {
            "fixed_split": evaluate_fixed_split(
                contexts,
                model_name=model_name,
            ),
            "game_cv": evaluate_game_cv(
                contexts,
                model_name=model_name,
            ),
        }
    best = max(
        report["models"].values(),
        key=lambda item: item["game_cv"]["summary"]["top1_accuracy"],
    )
    report["decision"] = (
        "candidate_for_outcome_test"
        if (
            best["game_cv"]["summary"]["top1_accuracy"]
            > best["game_cv"]["summary"]["repeat_top1_accuracy"]
            and best["game_cv"]["summary"]["game_win_tie_loss"]["win"]
            > best["game_cv"]["summary"]["game_win_tie_loss"]["loss"]
        )
        else "reject_no_robust_increment_over_repeat_last"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC3_OBJECT_RANKER_AUDIT.json",
    )
    args = parser.parse_args()
    report = run(args.dataset)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
