"""Gate a production behavioral-twin model with pre-action tabular features."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from src.audit_arc3_reset_retry_similarity import normalize_action
from src.audit_arc3_route_recovery_rich_features import (
    component_features,
    transition_features,
)
from src.audit_arc3_short_horizon_route_recovery import _board_digest
from src.train_arc3_qwen_counterfactual_direction_lora import make_game_folds


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVENTS = ROOT / "remote_outputs"
DEFAULT_JSON = ROOT / "research" / "ARC3_PRODUCTION_ACTION_TWIN_GATE_20261031.json"
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_PRODUCTION_ACTION_TWIN_GATE_20261031.md"
)
ACTIONS = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")
ACTION_ID = {action: index for index, action in enumerate(ACTIONS)}
LOOKBACK = 8


def _valid_actions(event: dict[str, Any]) -> list[str]:
    reverse = {
        1: "UP",
        2: "DOWN",
        3: "LEFT",
        4: "RIGHT",
        5: "SPACE",
    }
    available = event.get("valid_actions")
    if isinstance(available, list):
        result = []
        for value in available:
            if isinstance(value, str):
                action = normalize_action(value)
                if action in ACTION_ID:
                    result.append(action)
            elif int(value) in reverse:
                result.append(reverse[int(value)])
        if result:
            return list(dict.fromkeys(result))
    return list(ACTIONS)


def _duplicate_signature(
    board: np.ndarray,
    level: int,
    recent_actions: list[str],
    valid_actions: list[str],
) -> str:
    payload = json.dumps(
        {
            "board": _board_digest(board),
            "level": int(level),
            "recent": recent_actions[-LOOKBACK:],
            "valid": sorted(valid_actions),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _history_features(
    frames: list[np.ndarray],
    actions: list[str],
    action_index: int,
    valid_actions: list[str],
    event: dict[str, Any],
) -> list[float]:
    board = frames[action_index]
    global_history = [""] * LOOKBACK
    history_actions = actions[max(0, action_index - LOOKBACK + 1) : action_index + 1]
    global_history[-len(history_actions) :] = history_actions
    recent_effects = [
        transition_features(frames[index - 1], frames[index])
        for index in range(max(1, action_index - LOOKBACK + 1), action_index + 1)
    ]
    if recent_effects:
        target_independent_history = [
            statistics.mean(effect["noop"] for effect in recent_effects),
            statistics.mean(effect["interior"] for effect in recent_effects),
            statistics.mean(effect["changed"] for effect in recent_effects),
        ]
    else:
        target_independent_history = [0.0, 0.0, 0.0]
    counts = Counter(action for action in history_actions if action in ACTION_ID)
    valid_mask = [float(action in valid_actions) for action in ACTIONS]
    previous_effect = (
        transition_features(frames[action_index - 1], frames[action_index])
        if action_index > 0
        else {
            "noop": 0.0,
            "changed": 0.0,
            "interior": 0.0,
            "border": 0.0,
            "hud_only": 0.0,
            "bbox": 0.0,
        }
    )
    action_frequencies = [
        counts[action] / max(1, len(history_actions))
        for action in ACTIONS
    ]
    return [
        *component_features(board),
        *action_frequencies,
        len(set(history_actions)) / 5.0,
        sum(
            history_actions[index] != history_actions[index - 1]
            for index in range(1, len(history_actions))
        )
        / max(1, len(history_actions) - 1),
        *previous_effect.values(),
        *target_independent_history,
        *valid_mask,
        float(int(event.get("level", 1) or 1)) / 10.0,
        float(int(event.get("score", 0) or 0)) / 10.0,
    ]


def _rows(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def extract_dataset(events_root: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    paths = sorted(events_root.glob("*/artifacts/*_p0_events.jsonl"))
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    audit = Counter()
    for path in paths:
        event_rows = _rows(path)
        initial = next(
            (event for event in event_rows if event.get("type") == "initial"),
            None,
        )
        if initial is None:
            audit["missing_initial"] += 1
            continue
        frames = [np.asarray(initial["board"], dtype=np.int16)]
        actions = []
        action_events = []
        for event in event_rows:
            if event.get("type") != "action":
                continue
            action = normalize_action(event.get("action_display"))
            before_event = (
                action_events[-1]
                if action_events
                else initial
            )
            valid = _valid_actions(before_event)
            if (
                action in ACTION_ID
                and int(event.get("batch_size", 1) or 1) == 1
            ):
                board = frames[-1]
                recent = actions[-LOOKBACK:]
                signature = _duplicate_signature(
                    board,
                    int(before_event.get("level", 1) or 1),
                    recent,
                    valid,
                )
                features = _history_features(
                    frames,
                    actions,
                    len(frames) - 1,
                    valid,
                    before_event,
                )
                groups[signature].append(
                    {
                        "game": path.name.split("-")[0],
                        "file": str(path.relative_to(ROOT)),
                        "level": int(before_event.get("level", 1) or 1),
                        "action": action,
                        "features": features,
                        "valid_actions": valid,
                        "last_action": actions[-1] if actions else "",
                    }
                )
            else:
                audit["excluded_action"] += 1
            actions.append(action)
            frames.append(np.asarray(event["board"], dtype=np.int16))
            action_events.append(event)
    deduplicated = []
    ambiguous = 0
    for signature, rows in groups.items():
        targets = Counter(row["action"] for row in rows)
        target, count = targets.most_common(1)[0]
        if len(targets) > 1:
            ambiguous += 1
        representative = next(row for row in rows if row["action"] == target)
        deduplicated.append(
            {
                "signature": signature,
                "game": representative["game"],
                "level": representative["level"],
                "action": target,
                "features": representative["features"],
                "valid_actions": representative["valid_actions"],
                "last_action": representative["last_action"],
                "duplicate_count": len(rows),
                "target_majority_fraction": count / len(rows),
            }
        )
    return deduplicated, {
        "event_files": len(paths),
        "raw_unique_state_signatures": len(groups),
        "raw_rows": sum(len(rows) for rows in groups.values()),
        "deduplicated_rows": len(deduplicated),
        "ambiguous_target_groups": ambiguous,
        **dict(audit),
    }


def _cluster_bootstrap(by_game: dict[str, list[float]]) -> list[float]:
    games = sorted(by_game)
    rng = random.Random(20261031)
    draws = []
    for _ in range(5000):
        sample = [rng.choice(games) for _ in games]
        values = [value for game in sample for value in by_game[game]]
        draws.append(statistics.mean(values))
    draws.sort()
    return [
        draws[int(0.025 * (len(draws) - 1))],
        draws[int(0.975 * (len(draws) - 1))],
    ]


def evaluate(
    records: list[dict[str, Any]],
    *,
    seed: int,
) -> dict[str, Any]:
    folds = make_game_folds(records, 5)
    probabilities = {}
    for fold in range(5):
        train = [row for row in records if folds[row["game"]] != fold]
        test = [row for row in records if folds[row["game"]] == fold]
        model = ExtraTreesClassifier(
            n_estimators=512,
            max_depth=10,
            min_samples_leaf=4,
            class_weight="balanced",
            random_state=seed + fold,
            n_jobs=1,
        )
        model.fit(
            np.asarray([row["features"] for row in train], dtype=float),
            np.asarray([ACTION_ID[row["action"]] for row in train], dtype=int),
            sample_weight=np.asarray(
                [1.0 / math.sqrt(row["duplicate_count"]) for row in train],
                dtype=float,
            ),
        )
        if not test:
            continue
        prediction = model.predict_proba(
            np.asarray([row["features"] for row in test], dtype=float)
        )
        class_ids = list(model.classes_)
        for row, values in zip(test, prediction, strict=True):
            probabilities[row["signature"]] = {
                action: float(values[class_ids.index(ACTION_ID[action])])
                for action in ACTIONS
                if ACTION_ID[action] in class_ids
            }
    rows = []
    for record in records:
        scores = probabilities.get(record["signature"])
        if scores is None:
            continue
        valid_scores = {
            action: score
            for action, score in scores.items()
            if action in record["valid_actions"]
        }
        prediction = max(
            valid_scores,
            key=lambda action: (valid_scores[action], -ACTION_ID[action]),
        )
        repeat = (
            record["last_action"]
            if record["last_action"] in record["valid_actions"]
            else "UP"
        )
        rows.append(
            {
                "game": record["game"],
                "level": record["level"],
                "target": record["action"],
                "prediction": prediction,
                "repeat_last": repeat,
                "model_hit": prediction == record["action"],
                "repeat_hit": repeat == record["action"],
                "duplicate_count": record["duplicate_count"],
            }
        )
    by_game = defaultdict(list)
    per_game = {}
    for row in rows:
        by_game[row["game"]].append(
            float(row["model_hit"]) - float(row["repeat_hit"])
        )
    for game, deltas in sorted(by_game.items()):
        game_rows = [row for row in rows if row["game"] == game]
        per_game[game] = {
            "rows": len(game_rows),
            "model_top1": statistics.mean(
                row["model_hit"] for row in game_rows
            ),
            "repeat_last_top1": statistics.mean(
                row["repeat_hit"] for row in game_rows
            ),
            "delta": statistics.mean(deltas),
        }
    wins = sum(value > 1e-12 for value in (row["delta"] for row in per_game.values()))
    losses = sum(value < -1e-12 for value in (row["delta"] for row in per_game.values()))
    return {
        "rows": rows,
        "metrics": {
            "rows": len(rows),
            "games": len(per_game),
            "model_top1": statistics.mean(row["model_hit"] for row in rows),
            "repeat_last_top1": statistics.mean(
                row["repeat_hit"] for row in rows
            ),
            "mean_game_delta": statistics.mean(
                row["delta"] for row in per_game.values()
            ),
            "game_win_tie_loss": {
                "win": wins,
                "tie": len(per_game) - wins - losses,
                "loss": losses,
            },
            "game_cluster_bootstrap_95": _cluster_bootstrap(by_game),
            "per_game": per_game,
        },
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    records, extraction = extract_dataset(args.events_root)
    evaluation = evaluate(records, seed=args.seed)
    metrics = evaluation["metrics"]
    passed = (
        metrics["model_top1"] - metrics["repeat_last_top1"] >= args.mde
        and metrics["game_cluster_bootstrap_95"][0] > 0
        and metrics["game_win_tie_loss"]["win"] >= 7
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "plan": str(args.plan.resolve()),
        "events_root": str(args.events_root.resolve()),
        "extraction": extraction,
        "feature_boundary": (
            "Current and prior boards, prior actions/effects, valid-action "
            "mask, score and level only."
        ),
        "evaluation": evaluation,
        "decision": {
            "passed": passed,
            "status": "pass_to_neural_twin_preflight" if passed else "kill",
            "reason": (
                "The tabular production-action twin clears all game-disjoint gates."
                if passed
                else "At least one repeat-last, game-cluster, seven-game, or MDE gate failed."
            ),
        },
        "claim_boundary": (
            "Observational action imitation on public production logs. It is "
            "not a causal policy surrogate, hidden-score estimate, or "
            "authorization to train a LoRA, integrate a candidate, push, run "
            "dev, or submit."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    metrics = report["evaluation"]["metrics"]
    return "\n".join(
        [
            "# ARC3 Production Action-Twin Gate",
            "",
            f"Recorded: `{report['created_at']}`",
            "",
            "## Data",
            "",
            f"- Event files: `{report['extraction']['event_files']}`",
            f"- Raw keyboard states: `{report['extraction']['raw_rows']}`",
            f"- Unique state signatures: `{report['extraction']['deduplicated_rows']}`",
            "",
            "## Game-disjoint OOF",
            "",
            "| Metric | Value |",
            "|---|---:|",
            f"| Model top-1 | {metrics['model_top1']:.4f} |",
            f"| Repeat-last | {metrics['repeat_last_top1']:.4f} |",
            f"| Mean game delta | {metrics['mean_game_delta']:+.4f} |",
            "| Game W/T/L | "
            f"{metrics['game_win_tie_loss']['win']}/"
            f"{metrics['game_win_tie_loss']['tie']}/"
            f"{metrics['game_win_tie_loss']['loss']} |",
            "| Cluster bootstrap 95% | "
            f"[{metrics['game_cluster_bootstrap_95'][0]:+.4f}, "
            f"{metrics['game_cluster_bootstrap_95'][1]:+.4f}] |",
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
    parser.add_argument("--events-root", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument(
        "--plan",
        type=Path,
        default=(
            ROOT
            / "research"
            / "experiments"
            / "plans"
            / "arc3_production_action_twin_gate_prereg.json"
        ),
    )
    parser.add_argument("--seed", type=int, default=20261031)
    parser.add_argument("--mde", type=float, default=0.05)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--output-markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_report(args)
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
