"""Extract and audit short-horizon recovery labels on public ARC3 routes.

This pilot tests a deferred direction from the ARC3 data plan: whether a legal
control can recover to a later exact state on a verified successful route
within a small action budget. It trains only on the official public games.
Parametric-25 and Skyfall generated games remain evaluation-only.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import statistics
import sys
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from src.arc3_tree_direction_advisor import (
    ACTION_TO_ID,
    _features as _observable_features,
    _numeric_board,
)
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET,
    _available_control_names,
    _checkpoint_indices,
    _game_source,
    _load_module,
    _normalize_action,
    _replay_route,
)
from src.audit_arc3_safe_arbiter_v3_replacements import (
    game_grid,
    perform_action,
)
from src.train_arc3_qwen_counterfactual_direction_lora import make_game_folds


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "research" / "ARC3_SHORT_HORIZON_ROUTE_RECOVERY.json"
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_SHORT_HORIZON_ROUTE_RECOVERY.md"
)
DEFAULT_OFFSETS = (2, 4, 8)
MAX_EXTRA_ACTIONS = 4
LOOKAHEAD_ROUTE_ACTIONS = 8
BOOTSTRAP_ITERATIONS = 5000
BOOTSTRAP_SEED = 20261031
CONTROL_ORDER = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")
LOGICAL_EXCLUDE = {
    "_action",
    "_action_complete",
    "_action_count",
    "_state",
    "_next_level",
    "_full_reset",
    "_camera",
    "flqblmrxsla",
}


def _register_pickle_classes(value: Any, seen: set[int] | None = None) -> None:
    """Expose dynamically loaded route classes under their advertised module."""

    if seen is None:
        seen = set()
    identifier = id(value)
    if identifier in seen:
        return
    seen.add(identifier)
    if isinstance(value, np.ndarray):
        return
    if isinstance(value, dict):
        for key, item in value.items():
            _register_pickle_classes(key, seen)
            _register_pickle_classes(item, seen)
        return
    if isinstance(value, (list, tuple, set, frozenset)):
        for item in value:
            _register_pickle_classes(item, seen)
        return
    cls = value.__class__
    module_name = str(getattr(cls, "__module__", ""))
    module = sys.modules.get(module_name)
    if module is not None and module_name.startswith("optimal_"):
        setattr(module, cls.__name__, cls)
    attributes = getattr(value, "__dict__", None)
    if isinstance(attributes, dict):
        _register_pickle_classes(attributes, seen)


def _board_digest(board: np.ndarray) -> str:
    values = np.asarray(board, dtype=np.int16)
    return hashlib.sha256(
        values.shape.__repr__().encode("ascii") + values.tobytes()
    ).hexdigest()


def _canonical(value: Any, seen: set[int] | None = None) -> Any:
    if seen is None:
        seen = set()
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        array = np.asarray(value)
        return {
            "__ndarray__": True,
            "dtype": str(array.dtype),
            "shape": list(array.shape),
            "sha256": hashlib.sha256(array.tobytes()).hexdigest(),
        }
    identifier = id(value)
    if identifier in seen:
        return {"__cycle__": value.__class__.__name__}
    seen.add(identifier)
    if isinstance(value, dict):
        return {
            str(key): _canonical(item, seen)
            for key, item in sorted(value.items(), key=lambda pair: str(pair[0]))
        }
    if isinstance(value, (list, tuple)):
        return [_canonical(item, seen) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted(
            (_canonical(item, seen) for item in value),
            key=lambda item: json.dumps(item, sort_keys=True, default=str),
        )
    if hasattr(value, "name") and value.__class__.__module__.startswith("arcengine"):
        return {
            "__enum__": f"{value.__class__.__name__}:{value.name}",
        }
    attributes = {}
    raw = getattr(value, "__dict__", None)
    if isinstance(raw, dict):
        attributes.update(raw)
    for cls in value.__class__.__mro__:
        slots = getattr(cls, "__slots__", ())
        if isinstance(slots, str):
            slots = (slots,)
        for slot in slots:
            if slot.startswith("__") or slot in attributes:
                continue
            try:
                attributes[slot] = getattr(value, slot)
            except AttributeError:
                pass
    return {
        "__class__": (
            f"{value.__class__.__module__}.{value.__class__.__name__}"
        ),
        "__attrs__": {
            key: _canonical(item, seen)
            for key, item in sorted(attributes.items())
            if key not in LOGICAL_EXCLUDE
        },
    }


def _structural_logical_digest(game: Any) -> str:
    payload = _canonical(game)
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _available_controls(game: Any) -> list[str]:
    reverse = {
        1: "UP",
        2: "DOWN",
        3: "LEFT",
        4: "RIGHT",
        5: "SPACE",
    }
    return [
        reverse[int(value)]
        for value in (getattr(game, "_available_actions", []) or [])
        if int(value) in reverse
    ]


def _changed_features(before: np.ndarray, after: np.ndarray) -> list[float]:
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
    border_changed = int((changed & border).sum())
    interior_changed = count - border_changed
    rows, cols = np.nonzero(changed)
    bbox_area = (
        int((rows.max() - rows.min() + 1) * (cols.max() - cols.min() + 1))
        if count
        else 0
    )
    old_colors = {int(value) for value in left[changed]}
    new_colors = {int(value) for value in right[changed]}
    return [
        float(count > 0),
        count / max(1, changed.size),
        interior_changed / max(1, changed.size),
        border_changed / max(1, changed.size),
        float(interior_changed > 0),
        len(old_colors | new_colors) / 16.0,
        bbox_area / max(1, changed.size),
    ]


def _candidate_features(
    game: Any,
    action: str,
    history_ids: list[int],
) -> tuple[list[float], dict[str, Any]]:
    before = game_grid(game)
    board = before
    base = _observable_features(board, ACTION_TO_ID[action], history_ids)
    metadata = {
        "pre_action_only": True,
        "last_score": int(getattr(game, "_score", 0) or 0),
        "last_level_index": int(
            getattr(game, "_current_level_index", -1)
        ),
        "last_state": str(getattr(game, "_state", "")),
    }
    return base, metadata


def _future_targets(
    action_index: int,
    action_count: int,
    snapshots: dict[int, Any],
) -> dict[str, Any]:
    targets = {}
    for index in range(
        action_index + 1,
        min(action_count, action_index + LOOKAHEAD_ROUTE_ACTIONS + 1),
    ):
        snapshot = snapshots.get(index)
        if snapshot is None:
            continue
        targets[_board_digest(game_grid(snapshot))] = {
            "action_index": index,
            "game": snapshot,
            "logical_sha256": _structural_logical_digest(snapshot),
        }
    return targets


def _matches_target(game: Any, targets: dict[str, Any]) -> bool:
    board = _board_digest(game_grid(game))
    target = targets.get(board)
    if target is None:
        return False
    return _structural_logical_digest(game) == target["logical_sha256"]


def recovery_distance(
    checkpoint: Any,
    candidate: str,
    targets: dict[str, Any],
    *,
    max_extra_actions: int,
) -> int | None:
    branch = copy.deepcopy(checkpoint)
    perform_action(branch, candidate)
    if _matches_target(branch, targets):
        return 0
    queue = deque([(branch, 0)])
    seen = {
        (
            _board_digest(game_grid(branch)),
            int(getattr(branch, "_score", 0) or 0),
            int(getattr(branch, "_current_level_index", -1)),
            int(getattr(branch, "_action_count", 0) or 0),
        )
    }
    while queue:
        state, depth = queue.popleft()
        if depth >= max_extra_actions:
            continue
        for action in _available_controls(state):
            trial = copy.deepcopy(state)
            perform_action(trial, action)
            if _matches_target(trial, targets):
                return depth + 1
            key = (
                _board_digest(game_grid(trial)),
                int(getattr(trial, "_score", 0) or 0),
                int(getattr(trial, "_current_level_index", -1)),
                int(getattr(trial, "_action_count", 0) or 0),
            )
            if key in seen:
                continue
            seen.add(key)
            queue.append((trial, depth + 1))
    return None


def _route_action_ids(actions: list[str], end: int) -> list[int]:
    return [
        ACTION_TO_ID[action]
        for action in actions[max(0, end - 12) : end]
        if action in ACTION_TO_ID
    ]


def extract_game_records(
    route_path: Path,
    dataset: Path,
    *,
    offsets: tuple[int, ...],
    max_extra_actions: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    route = json.loads(route_path.read_text(encoding="utf-8"))
    # The shared route replay loader intentionally returns a local module.
    # Register one equivalent module under the class's advertised name so the
    # deep-state digest can pickle generated ARCBaseGame subclasses.
    source = _game_source(dataset, str(route["game_name"]))
    sys.modules.setdefault(
        f"optimal_{route['game_name']}",
        _load_module(source, f"optimal_{route['game_name']}"),
    )
    checkpoints = _checkpoint_indices(route, offsets=offsets)
    all_indices = {
        int(checkpoint["action_index"]) for checkpoint in checkpoints
    }
    for checkpoint in checkpoints:
        action_index = int(checkpoint["action_index"])
        all_indices.update(
            range(
                action_index + 1,
                min(
                    len(route["flat_actions"]),
                    action_index + LOOKAHEAD_ROUTE_ACTIONS + 1,
                ),
            )
        )
    replay = _replay_route(route, dataset, all_indices)
    for snapshot in replay["snapshots"].values():
        _register_pickle_classes(snapshot)
    actions = replay["actions"][1:]
    records = []
    audit = Counter()
    for checkpoint in checkpoints:
        action_index = int(checkpoint["action_index"])
        state = replay["snapshots"].get(action_index)
        if state is None:
            audit["missing_checkpoint_snapshot"] += 1
            continue
        candidates = _available_controls(state)
        if len(candidates) < 2:
            audit["too_few_control_candidates"] += 1
            continue
        targets = _future_targets(
            action_index,
            len(route["flat_actions"]),
            replay["snapshots"],
        )
        if not targets:
            audit["missing_future_targets"] += 1
            continue
        history_ids = _route_action_ids(actions, action_index)
        rows = []
        for action in candidates:
            features, metadata = _candidate_features(
                state,
                action,
                history_ids,
            )
            distance = recovery_distance(
                state,
                action,
                targets,
                max_extra_actions=max_extra_actions,
            )
            rows.append(
                {
                    "action": action,
                    "features": features,
                    "metadata": metadata,
                    "recoverable": distance is not None,
                    "recovery_extra_actions": distance,
                    "is_route_next": action
                    == _normalize_action(actions[action_index]),
                }
            )
        positive_count = sum(row["recoverable"] for row in rows)
        if positive_count == 0 or positive_count == len(rows):
            audit["degenerate_group"] += 1
            continue
        last_action = (
            _normalize_action(actions[action_index - 1])
            if action_index > 0
            else ""
        )
        records.append(
            {
                "record_id": (
                    f"{route['game_name']}:L{checkpoint['level']}:"
                    f"O{checkpoint['offset']}"
                ),
                "game": str(route["game_name"]),
                "level": int(checkpoint["level"]),
                "offset": int(checkpoint["offset"]),
                "action_index": action_index,
                "last_action": last_action,
                "candidates": rows,
            }
        )
        audit["accepted_groups"] += 1
        audit["positive_candidates"] += positive_count
        audit["candidates"] += len(rows)
    audit["checkpoints"] = len(checkpoints)
    return records, dict(audit)


def _rank(
    group: dict[str, Any],
    probabilities: np.ndarray,
) -> dict[str, Any]:
    rows = group["candidates"]
    order = sorted(
        range(len(rows)),
        key=lambda index: (
            -float(probabilities[index]),
            CONTROL_ORDER.index(rows[index]["action"]),
        ),
    )
    prediction = rows[order[0]]
    random_hit = sum(row["recoverable"] for row in rows) / len(rows)
    repeat_index = next(
        (
            index
            for index, row in enumerate(rows)
            if row["action"] == group["last_action"]
        ),
        None,
    )
    return {
        "record_id": group["record_id"],
        "game": group["game"],
        "prediction": prediction["action"],
        "prediction_recoverable": prediction["recoverable"],
        "random_hit": random_hit,
        "repeat_last_hit": (
            rows[repeat_index]["recoverable"]
            if repeat_index is not None
            else False
        ),
        "route_next_hit": any(
            row["is_route_next"] and row["recoverable"]
            for row in rows
        ),
    }


def _cluster_bootstrap(
    by_game: dict[str, list[float]],
) -> list[float]:
    games = sorted(by_game)
    rng = random.Random(BOOTSTRAP_SEED)
    draws = []
    for _ in range(BOOTSTRAP_ITERATIONS):
        selected = [rng.choice(games) for _ in games]
        values = [value for game in selected for value in by_game[game]]
        draws.append(statistics.mean(values))
    draws.sort()
    return [
        draws[int(0.025 * (len(draws) - 1))],
        draws[int(0.975 * (len(draws) - 1))],
    ]


def train_and_evaluate(
    records: list[dict[str, Any]],
    *,
    folds: int,
    seed: int,
    feature_start: int = 0,
) -> dict[str, Any]:
    fold_by_game = make_game_folds(records, folds)
    predictions = {}
    fold_rows = []
    for fold in range(folds):
        train_records = [
            row for row in records if fold_by_game[row["game"]] != fold
        ]
        test_records = [
            row for row in records if fold_by_game[row["game"]] == fold
        ]
        train_x = []
        train_y = []
        weights = []
        for group in train_records:
            positive = sum(
                candidate["recoverable"]
                for candidate in group["candidates"]
            )
            negative = len(group["candidates"]) - positive
            for candidate in group["candidates"]:
                train_x.append(candidate["features"][feature_start:])
                train_y.append(int(candidate["recoverable"]))
                weights.append(
                    1.0 / max(1, len(group["candidates"]))
                    * (
                        0.5 / max(1, positive)
                        if candidate["recoverable"]
                        else 0.5 / max(1, negative)
                    )
                )
        model = ExtraTreesClassifier(
            n_estimators=256,
            max_depth=7,
            min_samples_leaf=4,
            class_weight="balanced",
            random_state=seed + fold,
            n_jobs=1,
        )
        model.fit(
            np.asarray(train_x, dtype=float),
            np.asarray(train_y, dtype=int),
            sample_weight=np.asarray(weights, dtype=float),
        )
        for group in test_records:
            probability = model.predict_proba(
                np.asarray(
                    [
                        candidate["features"][feature_start:]
                        for candidate in group["candidates"]
                    ],
                    dtype=float,
                )
            )[:, list(model.classes_).index(1)]
            predictions[group["record_id"]] = probability
        fold_rows.append(
            {
                "fold": fold,
                "train_games": sorted({row["game"] for row in train_records}),
                "test_games": sorted({row["game"] for row in test_records}),
                "train_groups": len(train_records),
                "test_groups": len(test_records),
            }
        )
    ranked = [
        _rank(group, predictions[group["record_id"]])
        for group in records
    ]
    by_game = defaultdict(list)
    for row in ranked:
        by_game[row["game"]].append(
            float(row["prediction_recoverable"]) - row["random_hit"]
        )
    per_game = {}
    for game, values in sorted(by_game.items()):
        game_rows = [row for row in ranked if row["game"] == game]
        delta = float(
            np.mean([row["prediction_recoverable"] for row in game_rows])
            - np.mean([row["random_hit"] for row in game_rows])
        )
        per_game[game] = {
            "groups": len(game_rows),
            "delta_top1_vs_random": delta,
            "repeat_last_top1": float(
                np.mean([row["repeat_last_hit"] for row in game_rows])
            ),
            "top1": float(
                np.mean(
                    [row["prediction_recoverable"] for row in game_rows]
                )
            ),
            "random_hit": float(
                np.mean([row["random_hit"] for row in game_rows])
            ),
        }
    deltas = [
        row["delta_top1_vs_random"] for row in per_game.values()
    ]
    wins = sum(delta > 1e-12 for delta in deltas)
    losses = sum(delta < -1e-12 for delta in deltas)
    mean_delta = statistics.mean(deltas) if deltas else 0.0
    ci = _cluster_bootstrap(by_game) if by_game else [0.0, 0.0]
    return {
        "folds": fold_rows,
        "metrics": {
            "groups": len(ranked),
            "games": len(by_game),
            "top1": float(
                np.mean([row["prediction_recoverable"] for row in ranked])
            ),
            "random_hit": float(
                np.mean([row["random_hit"] for row in ranked])
            ),
            "repeat_last_top1": float(
                np.mean([row["repeat_last_hit"] for row in ranked])
            ),
            "mean_game_delta": mean_delta,
            "game_cluster_bootstrap_95": ci,
            "game_win_tie_loss": {
                "win": wins,
                "tie": len(deltas) - wins - losses,
                "loss": losses,
            },
            "per_game": per_game,
        },
        "oof_rows": ranked,
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    route_paths = sorted((args.dataset / "routes").glob("*_route.json"))
    if args.max_games:
        route_paths = route_paths[: args.max_games]
    records = []
    extraction_audit = {}
    for path in route_paths:
        game_records, audit = extract_game_records(
            path,
            args.dataset,
            offsets=tuple(args.offsets),
            max_extra_actions=args.max_extra_actions,
        )
        records.extend(game_records)
        extraction_audit[path.stem.replace("_route", "")] = audit
    if len({row["game"] for row in records}) < 7:
        raise RuntimeError("fewer than seven games produced usable groups")
    if args.records_output is not None:
        args.records_output.parent.mkdir(parents=True, exist_ok=True)
        args.records_output.write_text(
            json.dumps(records, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    evaluation = train_and_evaluate(
        records,
        folds=args.folds,
        seed=args.seed,
    )
    ablation = train_and_evaluate(
        records,
        folds=args.folds,
        seed=args.seed,
        feature_start=5,
    )
    metrics = evaluation["metrics"]
    passed = (
        metrics["mean_game_delta"] >= args.mde
        and metrics["game_cluster_bootstrap_95"][0] > 0
        and metrics["game_win_tie_loss"]["win"] >= 7
        and metrics["top1"] > metrics["repeat_last_top1"]
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "plan": str(args.plan.resolve()),
        "dataset": str(args.dataset.resolve()),
        "protocol": {
            "offsets": list(args.offsets),
            "max_extra_actions": args.max_extra_actions,
            "lookahead_route_actions": LOOKAHEAD_ROUTE_ACTIONS,
            "pre_action_observable_only": True,
            "folds": args.folds,
            "seed": args.seed,
            "mde": args.mde,
        },
        "extraction": {
            "games": extraction_audit,
            "total_groups": len(records),
            "total_candidates": sum(
                len(row["candidates"]) for row in records
            ),
            "positive_candidates": sum(
                candidate["recoverable"]
                for row in records
                for candidate in row["candidates"]
            ),
        },
        "evaluation": evaluation,
        "ablation_no_action_onehot": ablation,
        "decision": {
            "status": "pass_to_ood" if passed else "kill",
            "passed": passed,
            "reason": (
                "OOF top-1 clears the preregistered MDE, game-cluster lower "
                "bound, seven-game win gate, and repeat-last kill rule."
                if passed
                else (
                    "At least one preregistered OOF gate failed. The "
                    "repeat-last guard is mandatory: a model above random but "
                    "below repeat-last is not actionable."
                )
            ),
        },
        "claim_boundary": (
            "Official-public route-recovery pilot only. It is not a complete-"
            "game policy, hidden-score estimate, or authorization to train an "
            "adapter or request dev."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    metrics = report["evaluation"]["metrics"]
    lines = [
        "# ARC3 Short-Horizon Route Recovery",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Protocol",
        "",
        f"- Offsets: `{report['protocol']['offsets']}`",
        "- Candidate recovery budget: "
        f"`{report['protocol']['max_extra_actions']}` extra primitive actions",
        "- Future route window: "
        f"`{report['protocol']['lookahead_route_actions']}` actions",
        f"- Game-disjoint folds: `{report['protocol']['folds']}`",
        f"- MDE: `{report['protocol']['mde']:.3f}` absolute top-1",
        "",
        "## Data",
        "",
        f"- Groups: `{report['extraction']['total_groups']}`",
        f"- Candidates: `{report['extraction']['total_candidates']}`",
        f"- Positive candidates: `{report['extraction']['positive_candidates']}`",
        "",
        "## OOF result",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Top-1 recovery hit | {metrics['top1']:.4f} |",
        f"| Random-hit | {metrics['random_hit']:.4f} |",
        f"| Repeat-last top-1 | {metrics['repeat_last_top1']:.4f} |",
        f"| Mean game delta | {metrics['mean_game_delta']:+.4f} |",
        "| Game W/T/L | "
        f"{metrics['game_win_tie_loss']['win']}/"
        f"{metrics['game_win_tie_loss']['tie']}/"
        f"{metrics['game_win_tie_loss']['loss']} |",
        "| Cluster bootstrap 95% | "
        f"[{metrics['game_cluster_bootstrap_95'][0]:+.4f}, "
        f"{metrics['game_cluster_bootstrap_95'][1]:+.4f}] |",
        "| No-action-one-hot ablation top-1 | "
        f"{report['ablation_no_action_onehot']['metrics']['top1']:.4f} |",
        "",
        "## Decision",
        "",
        f"- Status: `{report['decision']['status']}`",
        f"- Reason: {report['decision']['reason']}",
        "",
        report["claim_boundary"],
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--plan",
        type=Path,
        default=(
            ROOT
            / "research"
            / "experiments"
            / "plans"
            / "arc3_short_horizon_route_recovery_prereg.json"
        ),
    )
    parser.add_argument("--offsets", type=int, nargs="+", default=list(DEFAULT_OFFSETS))
    parser.add_argument("--max-extra-actions", type=int, default=MAX_EXTRA_ACTIONS)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=20261031)
    parser.add_argument("--mde", type=float, default=0.05)
    parser.add_argument("--max-games", type=int)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--output-markdown", type=Path, default=DEFAULT_MARKDOWN)
    parser.add_argument("--records-output", type=Path)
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
                "extraction": report["extraction"],
                "metrics": report["evaluation"]["metrics"],
                "decision": report["decision"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
