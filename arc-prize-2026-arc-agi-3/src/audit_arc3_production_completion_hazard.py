"""Game-disjoint completion hazard on archived production event logs."""

from __future__ import annotations

import argparse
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
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.audit_arc3_reset_retry_similarity import normalize_action
from src.audit_arc3_route_recovery_rich_features import (
    component_features,
    transition_features,
)
from src.audit_arc3_short_horizon_route_recovery import _board_digest
from src.train_arc3_qwen_counterfactual_direction_lora import make_game_folds


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVENTS = ROOT / "remote_outputs"
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_PRODUCTION_COMPLETION_HAZARD_20261031.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_PRODUCTION_COMPLETION_HAZARD_20261031.md"
)
LOOKBACK = 32
BASELINE_FEATURE_COUNT = 4


def _rows(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _state_features(
    *,
    frames: list[np.ndarray],
    actions: list[str],
    index: int,
    score: int,
    level: int,
    actions_since_progress: int,
    resets: int,
    attempts: int,
    level_start: int,
) -> tuple[list[float], list[float]]:
    start = max(1, index - LOOKBACK + 1)
    recent_actions = actions[start : index + 1]
    effects = [
        transition_features(frames[position - 1], frames[position])
        for position in range(start, index + 1)
    ]
    recent8 = effects[-8:]
    recent16 = effects[-16:]
    streaks = 1
    for position in range(len(recent_actions) - 1, 0, -1):
        if recent_actions[position] != recent_actions[position - 1]:
            break
        streaks += 1
    unique_states = len(
        {
            _board_digest(frames[position])
            for position in range(start, index + 1)
        }
    ) / max(1, len(effects))
    action_counts = Counter(recent_actions)
    click_fraction = sum(
        action.startswith("MOUSE") for action in recent_actions
    ) / max(1, len(recent_actions))
    control_fraction = sum(
        action in {"UP", "DOWN", "LEFT", "RIGHT", "SPACE"}
        for action in recent_actions
    ) / max(1, len(recent_actions))

    def mean(effect_rows: list[dict[str, float]], name: str) -> float:
        return (
            statistics.mean(row[name] for row in effect_rows)
            if effect_rows
            else 0.0
        )

    score_scale = max(1, score)
    baseline_features = [
        score / 10.0,
        level / 10.0,
        index / 1000.0,
        actions_since_progress / 200.0,
    ]
    rich_features = [
        *baseline_features,
        (index - level_start) / 200.0,
        resets / 10.0,
        attempts / 10.0,
        len(recent_actions) / 32.0,
        mean(recent8, "noop"),
        mean(recent8, "hud_only"),
        mean(recent8, "interior"),
        mean(recent16, "noop"),
        mean(recent16, "hud_only"),
        mean(recent16, "interior"),
        unique_states,
        len(action_counts) / 5.0,
        action_counts.most_common(1)[0][1] / max(1, len(recent_actions))
        if recent_actions
        else 0.0,
        streaks / 10.0,
        click_fraction,
        control_fraction,
        actions_since_progress / max(1, index + 1),
        score / max(1, level),
        score / max(1.0, score_scale + actions_since_progress / 100.0),
        *component_features(frames[index]),
    ]
    return baseline_features, rich_features


def extract_samples(
    events_root: Path,
    *,
    stride: int,
    first_sample: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    paths = sorted(events_root.glob("*/artifacts/*_p0_events.jsonl"))
    samples = []
    audit = Counter()
    for path in paths:
        rows = _rows(path)
        initial = next((row for row in rows if row.get("type") == "initial"), None)
        if initial is None:
            audit["missing_initial"] += 1
            continue
        action_rows = [row for row in rows if row.get("type") == "action"]
        if not action_rows:
            continue
        frames = [np.asarray(initial["board"], dtype=np.int16)]
        actions = []
        final_score = max(
            int(row.get("score", 0) or 0) for row in action_rows
        )
        score = int(initial.get("score", 0) or 0)
        level = int(initial.get("level", 1) or 1)
        actions_since_progress = 0
        level_start = 0
        resets = 0
        attempts = 1
        for index, row in enumerate(action_rows):
            action = normalize_action(row.get("action_display"))
            actions.append(action)
            frames.append(np.asarray(row["board"], dtype=np.int16))
            previous_score = score
            score = int(row.get("score", score) or score)
            level = int(row.get("level", level) or level)
            if action == "RESET":
                resets += 1
                attempts += 1
                actions_since_progress = 0
                level_start = index + 1
            elif score > previous_score:
                actions_since_progress = 0
                level_start = index + 1
            else:
                actions_since_progress += 1
            sample_at = (index + 1 - first_sample) % stride == 0
            if sample_at and index + 1 >= first_sample:
                baseline, rich = _state_features(
                    frames=frames,
                    actions=actions,
                    index=len(frames) - 1,
                    score=score,
                    level=level,
                    actions_since_progress=actions_since_progress,
                    resets=resets,
                    attempts=attempts,
                    level_start=level_start,
                )
                samples.append(
                    {
                        "run": str(path.relative_to(ROOT)),
                        "game": path.name.split("-")[0],
                        "action_index": index + 1,
                        "score": score,
                        "level": level,
                        "label": int(final_score > score),
                        "baseline_features": baseline,
                        "rich_features": rich,
                    }
                )
    audit["event_files"] = len(paths)
    audit["samples"] = len(samples)
    audit["positive_samples"] = sum(row["label"] for row in samples)
    return samples, dict(audit)


def _fit_predict(
    samples: list[dict[str, Any]],
    *,
    feature_key: str,
    model_kind: str,
    seed: int,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    folds = make_game_folds(samples, 5)
    predictions = np.full(len(samples), np.nan)
    fold_rows = []
    for fold in range(5):
        train_indices = [
            index
            for index, row in enumerate(samples)
            if folds[row["game"]] != fold
        ]
        test_indices = [
            index
            for index, row in enumerate(samples)
            if folds[row["game"]] == fold
        ]
        if not test_indices:
            continue
        x_train = np.asarray(
            [samples[index][feature_key] for index in train_indices],
            dtype=float,
        )
        y_train = np.asarray(
            [samples[index]["label"] for index in train_indices],
            dtype=int,
        )
        if model_kind == "logistic":
            model = make_pipeline(
                StandardScaler(),
                LogisticRegression(
                    class_weight="balanced",
                    max_iter=2000,
                    random_state=seed + fold,
                ),
            )
        elif model_kind == "extra_trees":
            model = ExtraTreesClassifier(
                n_estimators=512,
                max_depth=10,
                min_samples_leaf=8,
                class_weight="balanced",
                random_state=seed + fold,
                n_jobs=1,
            )
        else:
            raise ValueError(model_kind)
        model.fit(x_train, y_train)
        x_test = np.asarray(
            [samples[index][feature_key] for index in test_indices],
            dtype=float,
        )
        predictions[test_indices] = model.predict_proba(x_test)[
            :, list(model.classes_).index(1)
        ]
        test_games = sorted({samples[index]["game"] for index in test_indices})
        fold_rows.append({"fold": fold, "test_games": test_games})
    return predictions, fold_rows


def _per_game_auc(
    samples: list[dict[str, Any]],
    predictions: np.ndarray,
) -> dict[str, float]:
    by_game = defaultdict(list)
    for row, prediction in zip(samples, predictions, strict=True):
        if math.isfinite(float(prediction)):
            by_game[row["game"]].append((row["label"], float(prediction)))
    result = {}
    for game, rows in by_game.items():
        labels = np.asarray([row[0] for row in rows], dtype=int)
        if labels.min() == labels.max():
            continue
        result[game] = float(
            roc_auc_score(labels, [row[1] for row in rows])
        )
    return result


def _cluster_bootstrap(by_game: dict[str, float]) -> list[float]:
    games = sorted(by_game)
    rng = random.Random(20261031)
    values = []
    for _ in range(5000):
        sample = [rng.choice(games) for _ in games]
        values.append(statistics.mean(by_game[game] for game in sample))
    values.sort()
    return [
        values[int(0.025 * (len(values) - 1))],
        values[int(0.975 * (len(values) - 1))],
    ]


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    samples, extraction = extract_samples(
        args.events_root,
        stride=args.stride,
        first_sample=args.first_sample,
    )
    labels = np.asarray([row["label"] for row in samples], dtype=int)
    baseline_predictions, baseline_folds = _fit_predict(
        samples,
        feature_key="baseline_features",
        model_kind="logistic",
        seed=args.seed,
    )
    rich_predictions, rich_folds = _fit_predict(
        samples,
        feature_key="rich_features",
        model_kind="extra_trees",
        seed=args.seed,
    )
    valid = np.isfinite(baseline_predictions) & np.isfinite(rich_predictions)
    baseline_auc = float(roc_auc_score(labels[valid], baseline_predictions[valid]))
    rich_auc = float(roc_auc_score(labels[valid], rich_predictions[valid]))
    baseline_by_game = _per_game_auc(
        [row for row, keep in zip(samples, valid, strict=True) if keep],
        baseline_predictions[valid],
    )
    rich_by_game = _per_game_auc(
        [row for row, keep in zip(samples, valid, strict=True) if keep],
        rich_predictions[valid],
    )
    common_games = sorted(set(baseline_by_game) & set(rich_by_game))
    deltas = {
        game: rich_by_game[game] - baseline_by_game[game]
        for game in common_games
    }
    wins = sum(value > 1e-12 for value in deltas.values())
    losses = sum(value < -1e-12 for value in deltas.values())
    passed = (
        rich_auc - baseline_auc >= args.mde
        and wins >= 7
        and deltas
        and _cluster_bootstrap(deltas)[0] > 0
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "plan": str(args.plan.resolve()),
        "events_root": str(args.events_root.resolve()),
        "extraction": extraction,
        "sampling": {
            "stride": args.stride,
            "first_sample": args.first_sample,
        },
        "evaluation": {
            "samples_evaluated": int(valid.sum()),
            "positive_rate": float(labels[valid].mean()),
            "baseline_auc": baseline_auc,
            "rich_auc": rich_auc,
            "auc_delta": rich_auc - baseline_auc,
            "baseline_folds": baseline_folds,
            "rich_folds": rich_folds,
            "baseline_by_game": baseline_by_game,
            "rich_by_game": rich_by_game,
            "game_delta": deltas,
            "game_win_tie_loss": {
                "win": wins,
                "tie": len(deltas) - wins - losses,
                "loss": losses,
            },
            "game_cluster_bootstrap_95": (
                _cluster_bootstrap(deltas) if deltas else [0.0, 0.0]
            ),
        },
        "decision": {
            "passed": passed,
            "status": "pass_to_scheduler_simulation" if passed else "kill",
            "reason": (
                "Completion hazard clears the AUC, game, and cluster gates."
                if passed
                else "At least one AUC, game-improvement, or cluster gate failed."
            ),
        },
        "claim_boundary": (
            "Observational public production survival analysis only. It is not "
            "a causal scheduler result, hidden-score estimate, or authorization "
            "to integrate a candidate, push, run dev, or submit."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    evaluation = report["evaluation"]
    return "\n".join(
        [
            "# ARC3 Production Completion Hazard",
            "",
            f"Recorded: `{report['created_at']}`",
            "",
            "## Data",
            "",
            f"- Event files: `{report['extraction']['event_files']}`",
            f"- Raw samples: `{report['extraction']['samples']}`",
            f"- Evaluated samples: `{evaluation['samples_evaluated']}`",
            f"- Positive rate: `{evaluation['positive_rate']:.4f}`",
            "",
            "## Game-disjoint OOF",
            "",
            "| Metric | Value |",
            "|---|---:|",
            f"| Baseline AUC | {evaluation['baseline_auc']:.4f} |",
            f"| Rich AUC | {evaluation['rich_auc']:.4f} |",
            f"| AUC delta | {evaluation['auc_delta']:+.4f} |",
            "| Game W/T/L | "
            f"{evaluation['game_win_tie_loss']['win']}/"
            f"{evaluation['game_win_tie_loss']['tie']}/"
            f"{evaluation['game_win_tie_loss']['loss']} |",
            "| Cluster bootstrap 95% | "
            f"[{evaluation['game_cluster_bootstrap_95'][0]:+.4f}, "
            f"{evaluation['game_cluster_bootstrap_95'][1]:+.4f}] |",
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
            / "arc3_production_completion_hazard_prereg.json"
        ),
    )
    parser.add_argument("--stride", type=int, default=20)
    parser.add_argument("--first-sample", type=int, default=10)
    parser.add_argument("--seed", type=int, default=20261031)
    parser.add_argument("--mde", type=float, default=0.03)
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
                "evaluation": report["evaluation"],
                "decision": report["decision"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
