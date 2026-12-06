"""Audit richer pre-action features for short-horizon route recovery."""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from src.arc3_tree_direction_advisor import (
    ACTION_TO_ID,
    _features as _base_features,
)
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET,
    _replay_route,
)
from src.audit_arc3_short_horizon_route_recovery import (
    _available_controls,
    _board_digest,
    _cluster_bootstrap,
)
from src.train_arc3_qwen_counterfactual_direction_lora import make_game_folds


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RECORDS = (
    ROOT / "research" / "ARC3_SHORT_HORIZON_ROUTE_RECOVERY_RECORDS_20261031.json"
)
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_ROUTE_RECOVERY_RICH_FEATURES_20261031.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_ROUTE_RECOVERY_RICH_FEATURES_20261031.md"
)
BASE_FEATURE_COUNT = 14
LOOKBACK_TRANSITIONS = 8


def component_features(board: np.ndarray) -> list[float]:
    values = np.asarray(board, dtype=np.int16)
    height, width = values.shape
    counts = Counter(int(value) for value in values.flat)
    background = counts.most_common(1)[0][0]
    foreground = values != background
    seen = np.zeros(values.shape, dtype=bool)
    components = []
    for row in range(height):
        for col in range(width):
            if seen[row, col] or not foreground[row, col]:
                continue
            color = int(values[row, col])
            queue = deque([(row, col)])
            seen[row, col] = True
            cells = []
            while queue:
                current_row, current_col = queue.popleft()
                cells.append((current_row, current_col))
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
                        or not foreground[next_row, next_col]
                    ):
                        continue
                    seen[next_row, next_col] = True
                    queue.append((next_row, next_col))
            rows = [cell[0] for cell in cells]
            cols = [cell[1] for cell in cells]
            components.append(
                {
                    "size": len(cells),
                    "color": color,
                    "touches_border": (
                        min(rows) < 2
                        or min(cols) < 2
                        or max(rows) >= height - 2
                        or max(cols) >= width - 2
                    ),
                    "bbox_area": (
                        (max(rows) - min(rows) + 1)
                        * (max(cols) - min(cols) + 1)
                    ),
                }
            )
    sizes = np.asarray(
        [component["size"] for component in components],
        dtype=float,
    )
    total = max(1, values.size)
    rows, cols = np.nonzero(foreground)
    row_counts = np.bincount(rows, minlength=height).astype(float)
    col_counts = np.bincount(cols, minlength=width).astype(float)
    row_prob = row_counts / max(1.0, row_counts.sum())
    col_prob = col_counts / max(1.0, col_counts.sum())
    row_entropy = -sum(
        float(value) * math.log(max(value, 1e-12))
        for value in row_prob
        if value > 0
    ) / max(1.0, math.log(height))
    col_entropy = -sum(
        float(value) * math.log(max(value, 1e-12))
        for value in col_prob
        if value > 0
    ) / max(1.0, math.log(width))
    flip_h = np.fliplr(values)
    flip_v = np.flipud(values)
    rotate = np.rot90(values, 2)
    return [
        int(foreground.sum()) / total,
        len(counts) / 16.0,
        len({component["color"] for component in components}) / 16.0,
        len(components) / 64.0,
        int((sizes == 1).sum()) / max(1, len(sizes)),
        int(((sizes > 1) & (sizes <= 4)).sum()) / max(1, len(sizes)),
        int(((sizes > 4) & (sizes <= 16)).sum()) / max(1, len(sizes)),
        int((sizes > 16).sum()) / max(1, len(sizes)),
        float(sizes.max() / total) if len(sizes) else 0.0,
        float(sizes.mean() / total) if len(sizes) else 0.0,
        float(sizes.std() / total) if len(sizes) else 0.0,
        sum(component["touches_border"] for component in components)
        / max(1, len(components)),
        sum(component["bbox_area"] for component in components) / total,
        float(row_entropy),
        float(col_entropy),
        float(np.array_equal(values, flip_h)),
        float(np.array_equal(values, flip_v)),
        float(np.array_equal(values, rotate)),
        float(np.array_equal(values, values.T)),
        len(
            {
                (
                    component["color"],
                    component["size"],
                    component["bbox_area"],
                )
                for component in components
            }
        )
        / max(1, len(components)),
    ]


def transition_features(
    before: np.ndarray,
    after: np.ndarray,
) -> dict[str, float]:
    left = np.asarray(before, dtype=np.int16)
    right = np.asarray(after, dtype=np.int16)
    changed = left != right
    count = int(changed.sum())
    height, width = changed.shape
    border = np.zeros_like(changed, dtype=bool)
    if height > 4 and width > 4:
        border[:2, :] = True
        border[-2:, :] = True
        border[:, :2] = True
        border[:, -2:] = True
    border_count = int((changed & border).sum())
    interior_count = count - border_count
    rows, cols = np.nonzero(changed)
    bbox_area = (
        (rows.max() - rows.min() + 1) * (cols.max() - cols.min() + 1)
        if count
        else 0
    )
    return {
        "noop": float(count == 0),
        "changed": count / changed.size,
        "interior": interior_count / changed.size,
        "border": border_count / changed.size,
        "hud_only": float(border_count > 0 and interior_count == 0),
        "bbox": bbox_area / changed.size,
    }


def recent_history_features(
    frames: list[np.ndarray],
    actions: list[str],
    action_index: int,
    candidate: str,
) -> list[float]:
    candidate_id = ACTION_TO_ID[candidate]
    rows = []
    for index in range(
        max(1, action_index - LOOKBACK_TRANSITIONS + 1),
        action_index + 1,
    ):
        effect = transition_features(
            frames[index - 1],
            frames[index],
        )
        rows.append((ACTION_TO_ID.get(actions[index], 0), effect))
    if not rows:
        return [0.0] * 20
    candidate_rows = [effect for action_id, effect in rows if action_id == candidate_id]
    action_ids = [action_id for action_id, _ in rows]
    switches = sum(
        action_ids[index] != action_ids[index - 1]
        for index in range(1, len(action_ids))
    )
    last_action, last = rows[-1]
    previous_action, previous = rows[-2] if len(rows) > 1 else (0, last)
    return [
        float(last["noop"]),
        float(last["interior"] > 0),
        float(last["hud_only"]),
        last["changed"],
        last["interior"],
        last["border"],
        last["bbox"],
        float(previous["noop"]),
        float(last_action == candidate_id),
        float(last_action == candidate_id and last["noop"] > 0),
        float(
            {last_action, candidate_id} in ({1, 2}, {3, 4})
        ),
        len(set(action_ids)) / 5.0,
        switches / max(1, len(action_ids) - 1),
        len(candidate_rows) / max(1, len(rows)),
        (
            statistics.mean(effect["noop"] for effect in candidate_rows)
            if candidate_rows
            else -1.0
        ),
        (
            statistics.mean(effect["interior"] for effect in candidate_rows)
            if candidate_rows
            else -1.0
        ),
        (
            statistics.mean(effect["changed"] for effect in candidate_rows)
            if candidate_rows
            else -1.0
        ),
        statistics.mean(effect["noop"] for _, effect in rows),
        statistics.mean(effect["interior"] for _, effect in rows),
        statistics.mean(effect["changed"] for _, effect in rows),
    ]


def _route_records(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _groups(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def augment_records(
    records_path: Path,
    dataset: Path,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    records = _groups(records_path)
    by_game = defaultdict(list)
    for record in records:
        by_game[record["game"]].append(record)
    augmented = []
    missing = 0
    for game, game_records in sorted(by_game.items()):
        route_path = dataset / "routes" / f"{game}_route.json"
        route = json.loads(route_path.read_text(encoding="utf-8"))
        needed = {
            index
            for record in game_records
            for index in range(
                max(0, int(record["action_index"]) - LOOKBACK_TRANSITIONS),
                int(record["action_index"]) + 1,
            )
        }
        replay = _replay_route(route, dataset, needed)
        frames = replay["frames"]
        actions = replay["actions"]
        for record in game_records:
            action_index = int(record["action_index"])
            board = frames[action_index]
            board_features = component_features(board)
            for candidate in record["candidates"]:
                rich = [
                    *candidate["features"],
                    *board_features,
                    *recent_history_features(
                        frames,
                        actions,
                        action_index,
                        candidate["action"],
                    ),
                    int(getattr(replay["snapshots"].get(action_index), "_score", 0))
                    / 10.0,
                    int(record["level"]) / 10.0,
                ]
                augmented.append(
                    {
                        **record,
                        "rich_candidate": {
                            **candidate,
                            "rich_features": rich,
                        },
                    }
                )
    if missing:
        raise RuntimeError(f"missing {missing} checkpoint groups")
    # Each source group is repeated once per candidate. Rebuild groups so the
    # same checkpoint candidates stay together.
    grouped = {}
    for candidate_record in augmented:
        source = {
            key: vale
            for key, vale in candidate_record.items()
            if key != "rich_candidate"
        }
        record_id = source["record_id"]
        group = grouped.setdefault(
            record_id,
            {**source, "candidates": []},
        )
        group["candidates"].append(candidate_record["rich_candidate"])
    return list(grouped.values()), {
        "source_groups": len(records),
        "augmented_groups": len(grouped),
        "candidates": sum(len(group["candidates"]) for group in grouped.values()),
    }


def _rank_group(
    group: dict[str, Any],
    probabilities: np.ndarray,
) -> dict[str, Any]:
    order = sorted(
        range(len(group["candidates"])),
        key=lambda index: (
            -float(probabilities[index]),
            index,
        ),
    )
    prediction = group["candidates"][order[0]]
    repeat = next(
        (
            candidate
            for candidate in group["candidates"]
            if candidate["action"] == group["last_action"]
        ),
        None,
    )
    return {
        "record_id": group["record_id"],
        "game": group["game"],
        "prediction_recoverable": bool(prediction["recoverable"]),
        "repeat_last_hit": bool(repeat and repeat["recoverable"]),
        "random_hit": sum(
            candidate["recoverable"]
            for candidate in group["candidates"]
        )
        / len(group["candidates"]),
        "route_next_hit": any(
            candidate["is_route_next"] and candidate["recoverable"]
            for candidate in group["candidates"]
        ),
    }


def evaluate(
    groups: list[dict[str, Any]],
    *,
    feature_start: int,
    seed: int,
) -> dict[str, Any]:
    fold_by_game = make_game_folds(groups, 5)
    predictions = {}
    for fold in range(5):
        train_groups = [
            group for group in groups if fold_by_game[group["game"]] != fold
        ]
        test_groups = [
            group for group in groups if fold_by_game[group["game"]] == fold
        ]
        train_x = []
        train_y = []
        weights = []
        for group in train_groups:
            positives = sum(
                candidate["recoverable"]
                for candidate in group["candidates"]
            )
            negatives = len(group["candidates"]) - positives
            for candidate in group["candidates"]:
                train_x.append(candidate["rich_features"][feature_start:])
                train_y.append(int(candidate["recoverable"]))
                weights.append(
                    (
                        0.5 / max(1, positives)
                        if candidate["recoverable"]
                        else 0.5 / max(1, negatives)
                    )
                    / len(group["candidates"])
                )
        model = ExtraTreesClassifier(
            n_estimators=512,
            max_depth=6,
            min_samples_leaf=5,
            class_weight="balanced",
            random_state=seed + fold,
            n_jobs=1,
        )
        model.fit(
            np.asarray(train_x, dtype=float),
            np.asarray(train_y, dtype=int),
            sample_weight=np.asarray(weights, dtype=float),
        )
        for group in test_groups:
            predictions[group["record_id"]] = model.predict_proba(
                np.asarray(
                    [
                        candidate["rich_features"][feature_start:]
                        for candidate in group["candidates"]
                    ],
                    dtype=float,
                )
            )[:, list(model.classes_).index(1)]
    ranked = [
        _rank_group(group, predictions[group["record_id"]])
        for group in groups
    ]
    by_game = defaultdict(list)
    for row in ranked:
        by_game[row["game"]].append(
            float(row["prediction_recoverable"])
            - float(row["repeat_last_hit"])
        )
    per_game = {}
    for game in sorted(by_game):
        rows = [row for row in ranked if row["game"] == game]
        per_game[game] = {
            "groups": len(rows),
            "top1": statistics.mean(
                row["prediction_recoverable"] for row in rows
            ),
            "repeat_last_top1": statistics.mean(
                row["repeat_last_hit"] for row in rows
            ),
            "delta_vs_repeat_last": statistics.mean(
                float(row["prediction_recoverable"])
                - float(row["repeat_last_hit"])
                for row in rows
            ),
        }
    deltas = [
        row["delta_vs_repeat_last"] for row in per_game.values()
    ]
    wins = sum(delta > 1e-12 for delta in deltas)
    losses = sum(delta < -1e-12 for delta in deltas)
    return {
        "rows": ranked,
        "metrics": {
            "groups": len(ranked),
            "games": len(by_game),
            "top1": statistics.mean(
                row["prediction_recoverable"] for row in ranked
            ),
            "repeat_last_top1": statistics.mean(
                row["repeat_last_hit"] for row in ranked
            ),
            "random_hit": statistics.mean(
                row["random_hit"] for row in ranked
            ),
            "mean_game_delta_vs_repeat_last": statistics.mean(deltas),
            "game_win_tie_loss_vs_repeat_last": {
                "win": wins,
                "tie": len(deltas) - wins - losses,
                "loss": losses,
            },
            "game_cluster_bootstrap_95": _cluster_bootstrap(by_game),
            "per_game": per_game,
        },
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    groups, augmentation = augment_records(args.records, args.dataset)
    primary = evaluate(groups, feature_start=0, seed=args.seed)
    ablation = evaluate(groups, feature_start=5, seed=args.seed)
    metrics = primary["metrics"]
    passed = (
        metrics["top1"] - metrics["repeat_last_top1"] >= args.mde
        and metrics["game_cluster_bootstrap_95"][0] > 0
        and metrics["game_win_tie_loss_vs_repeat_last"]["win"] >= 7
        and (
            ablation["metrics"]["top1"]
            - ablation["metrics"]["repeat_last_top1"]
            >= args.mde
        )
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "plan": str(args.plan.resolve()),
        "records": str(args.records.resolve()),
        "dataset": str(args.dataset.resolve()),
        "augmentation": augmentation,
        "feature_boundary": (
            "Current and prior frames, prior actions/effects, candidate action, "
            "score and level only."
        ),
        "primary": primary,
        "no_action_onehot_ablation": ablation,
        "decision": {
            "passed": passed,
            "status": "pass_to_ood" if passed else "kill",
            "reason": (
                "Rich pre-action features clear every gate."
                if passed
                else "At least one repeat-last, game-cluster, seven-game, or "
                "action-one-hot ablation gate failed."
            ),
        },
        "claim_boundary": (
            "Official-public route-recovery ranking only. It is not a complete-"
            "game policy, hidden-score estimate, or authorization to train, "
            "integrate, push, run dev, or submit."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    metrics = report["primary"]["metrics"]
    ablation = report["no_action_onehot_ablation"]["metrics"]
    return "\n".join(
        [
            "# ARC3 Route Recovery: Rich Pre-Action Features",
            "",
            f"Recorded: `{report['created_at']}`",
            "",
            "## Data boundary",
            "",
            report["feature_boundary"],
            "",
            f"- Groups: `{report['augmentation']['augmented_groups']}`",
            f"- Candidates: `{report['augmentation']['candidates']}`",
            "",
            "## Game-disjoint OOF",
            "",
            "| Metric | Value |",
            "|---|---:|",
            f"| Rich-feature top-1 | {metrics['top1']:.4f} |",
            f"| Repeat-last | {metrics['repeat_last_top1']:.4f} |",
            f"| Random-hit | {metrics['random_hit']:.4f} |",
            f"| Mean game delta vs repeat-last | "
            f"{metrics['mean_game_delta_vs_repeat_last']:+.4f} |",
            "| Game W/T/L vs repeat-last | "
            f"{metrics['game_win_tie_loss_vs_repeat_last']['win']}/"
            f"{metrics['game_win_tie_loss_vs_repeat_last']['tie']}/"
            f"{metrics['game_win_tie_loss_vs_repeat_last']['loss']} |",
            "| Cluster bootstrap 95% | "
            f"[{metrics['game_cluster_bootstrap_95'][0]:+.4f}, "
            f"{metrics['game_cluster_bootstrap_95'][1]:+.4f}] |",
            f"| No-action-one-hot top-1 | {ablation['top1']:.4f} |",
            "",
            "## Decision",
            "",
            f"- Status: `{report['decision']['status']}`",
            f"- Reason: {report['decision']['reason']}",
            "",
            report["claim_boundary"],
            "",
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--records", type=Path, default=DEFAULT_RECORDS)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--plan",
        type=Path,
        default=(
            ROOT
            / "research"
            / "experiments"
            / "plans"
            / "arc3_route_recovery_rich_features_prereg.json"
        ),
    )
    parser.add_argument("--seed", type=int, default=20261031)
    parser.add_argument("--mde", type=float, default=0.05)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--output-markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_report(args)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "metrics": report["primary"]["metrics"],
                "ablation": report["no_action_onehot_ablation"]["metrics"],
                "decision": report["decision"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
