"""Audit a mathematically constrained staged ARC3 level-1 retry policy."""

from __future__ import annotations

import argparse
import json
import logging
import math
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from src.audit_arc3_state_alignment import (
    _runtime_imports,
    action_signature,
    state_hash,
    transition_effect,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK = (
    ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
)
DEFAULT_ENVIRONMENTS = (
    ROOT
    / "external"
    / "maoxin123_arc3_25_optimal"
    / "environment_files"
)
DEFAULT_JSON = ROOT / "research" / "ARC3_STAGED_RETRY_AUDIT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_STAGED_RETRY_AUDIT.md"
EARLY_THRESHOLDS = (120, 130, 140)
LATE_THRESHOLD = 170
CHECKPOINTS = (*EARLY_THRESHOLDS, LATE_THRESHOLD)
BOOTSTRAP_SEED = 20261025
BOOTSTRAP_REPLICATES = 5000
MDE_VS_CONTROL = 0.05


def checkpoint_features(
    states: Sequence[str],
    effects: Sequence[str],
    actions: Sequence[str],
    checkpoint: int,
) -> dict[str, float]:
    if len(actions) < checkpoint:
        raise ValueError("checkpoint exceeds trajectory length")
    effects20 = list(effects[:checkpoint][-20:])
    effects40 = list(effects[:checkpoint][-40:])
    states20 = list(states[: checkpoint + 1][-20:])

    def rate(window: Sequence[str], labels: set[str]) -> float:
        return (
            sum(value in labels for value in window) / len(window)
            if window
            else 0.0
        )

    return {
        "noop_hud20": rate(effects20, {"noop", "border_only"}),
        "noop_hud40": rate(effects40, {"noop", "border_only"}),
        "effective_change20": rate(
            effects20,
            {"local_change", "global_change"},
        ),
        "unique_state20": (
            len(set(states20)) / len(states20) if states20 else 0.0
        ),
    }


def level_score(human_actions: float, cost: float) -> float:
    return min(115.0, (human_actions / max(1.0, cost)) ** 2 * 100.0)


def replay_benchmark(
    benchmark_path: Path = DEFAULT_BENCHMARK,
    environments_dir: Path = DEFAULT_ENVIRONMENTS,
) -> dict[str, list[dict[str, Any]]]:
    """Replay public prefixes and retain observable checkpoint features."""

    logging.disable(logging.CRITICAL)
    Arcade, OperationMode, ActionInput, GameAction = _runtime_imports()
    benchmark = json.loads(benchmark_path.read_text(encoding="utf-8"))
    raw: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in benchmark.get("game_runs", []):
        raw[str(run["game_id"])].append(run)
    arcade = Arcade(
        operation_mode=OperationMode.OFFLINE,
        environments_dir=str(environments_dir),
    )
    grouped: dict[str, list[dict[str, Any]]] = {}
    for game_id, runs in sorted(raw.items()):
        scorecard = arcade.open_scorecard()
        env = arcade.make(game_id, scorecard_id=scorecard)
        game_class = env._game_class
        arcade.close_scorecard(scorecard)
        game_runs: list[dict[str, Any]] = []
        for run_index, run in enumerate(runs):
            game = game_class()
            observation = game.perform_action(
                ActionInput(id=GameAction.RESET),
                raw=True,
            )
            states = [state_hash(observation.frame[-1])]
            actions: list[str] = []
            effects: list[str] = []
            turn_ends: list[int] = []
            previous_frame = observation.frame[-1].copy()
            completed = False
            raw_history = list(run.get("history") or [])
            for history_index, history in enumerate(raw_history):
                if observation.levels_completed >= 1:
                    completed = True
                    break
                action = history["action"]
                observation = game.perform_action(
                    ActionInput(
                        id=GameAction.from_name(action["id"]),
                        data=action.get("data") or {},
                    ),
                    raw=True,
                )
                actions.append(action_signature(action))
                current_frame = observation.frame[-1]
                effects.append(
                    transition_effect(previous_frame, current_frame)
                )
                previous_frame = current_frame.copy()
                states.append(state_hash(current_frame))
                if observation.levels_completed >= 1:
                    completed = True
                    turn_ends.append(len(actions))
                    break
                next_tokens = (
                    int(
                        raw_history[history_index + 1].get(
                            "generated_tokens"
                        )
                        or 0
                    )
                    if history_index + 1 < len(raw_history)
                    else -1
                )
                if history_index + 1 == len(raw_history) or next_tokens > 0:
                    turn_ends.append(len(actions))
            if not turn_ends and actions:
                turn_ends.append(len(actions))

            reviews = {}
            for checkpoint in CHECKPOINTS:
                review_actions = next(
                    (
                        boundary
                        for boundary in sorted(set(turn_ends))
                        if boundary >= checkpoint
                        and (not completed or boundary < len(actions))
                    ),
                    None,
                )
                if review_actions is None:
                    reviews[str(checkpoint)] = None
                    continue
                reviews[str(checkpoint)] = {
                    "actions": review_actions,
                    "features": checkpoint_features(
                        states,
                        effects,
                        actions,
                        review_actions,
                    ),
                }
            game_runs.append(
                {
                    "run_index": run_index,
                    "completed": completed,
                    "level1_actions": len(actions),
                    "human_actions": float(
                        run.get("base_actions_per_level", [25.0])[0]
                    ),
                    "reviews": reviews,
                }
            )
        grouped[game_id.split("-", 1)[0]] = game_runs
    return grouped


def _second_attempt_score(
    runs: Sequence[dict[str, Any]],
    trigger_actions: int,
) -> float:
    human_actions = float(runs[0]["human_actions"])
    values = []
    for run in runs:
        cost = float(run["level1_actions"])
        values.append(
            level_score(
                human_actions,
                trigger_actions + 1.0 + cost,
            )
            if run["completed"] and cost <= trigger_actions
            else 0.0
        )
    return statistics.mean(values)


def _gate_passes(
    features: dict[str, float],
    feature: str,
    threshold: float,
) -> bool:
    if feature == "none":
        return False
    if feature.startswith("noop_hud20+"):
        if float(features.get("noop_hud20", 0.0)) < threshold:
            return False
        if (
            "effective_change20<=0.60" in feature
            and "unique_state20<=0.45" in feature
        ):
            return (
                float(features.get("effective_change20", 1.0)) <= 0.60
                and float(features.get("unique_state20", 1.0)) <= 0.45
            )
        if "unique_state20<=0.45" in feature:
            return float(features.get("unique_state20", 1.0)) <= 0.45
        if "unique_state20<=0.40" in feature:
            return float(features.get("unique_state20", 1.0)) <= 0.40
        return False
    return float(features.get(feature, 0.0)) >= threshold


def _bootstrap_lower(values_by_game: dict[str, float]) -> float:
    games = sorted(values_by_game)
    values = np.asarray([values_by_game[game] for game in games])
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    samples = np.empty(BOOTSTRAP_REPLICATES, dtype=float)
    for index in range(BOOTSTRAP_REPLICATES):
        samples[index] = values[
            rng.integers(0, len(values), len(values))
        ].mean()
    return float(np.quantile(samples, 0.025))


def evaluate_policy(
    grouped: dict[str, list[dict[str, Any]]],
    policy: tuple[int, int, str, float],
    *,
    games: Sequence[str] | None = None,
) -> dict[str, Any]:
    selected_games = list(games or sorted(grouped))
    early, late, feature, feature_threshold = policy
    deltas: dict[str, float] = {}
    resets = 0
    late_success_risk = 0
    late_success_examples: list[dict[str, Any]] = []
    for game in selected_games:
        runs = grouped[game]
        second_scores: dict[int, float] = {}
        policy_scores = []
        single_scores = []
        for run in runs:
            human_actions = float(run["human_actions"])
            cost = float(run["level1_actions"])
            completed = bool(run["completed"])
            first_score = (
                level_score(human_actions, cost) if completed else 0.0
            )
            single_scores.append(first_score)
            early_review = run["reviews"].get(str(early))
            late_review = run["reviews"].get(str(late))
            gated = (
                early < late
                and early_review is not None
                and _gate_passes(
                    early_review["features"],
                    feature,
                    feature_threshold,
                )
            )
            trigger = (
                int(early_review["actions"])
                if gated
                else (
                    int(late_review["actions"])
                    if late_review is not None
                    else None
                )
            )
            if trigger is None:
                policy_scores.append(first_score)
                continue
            resets += 1
            if gated and completed and trigger < cost <= late:
                late_success_risk += 1
                late_success_examples.append(
                    {
                        "game": game,
                        "run_index": int(run.get("run_index", -1)),
                        "level1_actions": int(cost),
                        "early_trigger_actions": trigger,
                        "features": dict(
                            early_review["features"]
                            if early_review is not None
                            else {}
                        ),
                    }
                )
            if trigger not in second_scores:
                second_scores[trigger] = _second_attempt_score(
                    runs,
                    trigger,
                )
            policy_scores.append(second_scores[trigger])
        delta = statistics.mean(policy_scores) - statistics.mean(
            single_scores
        )
        deltas[game] = delta
    return {
        "mean_delta": statistics.mean(deltas.values()),
        "minimum_game_delta": min(deltas.values()),
        "bootstrap_lower": _bootstrap_lower(deltas),
        "wins": sum(value > 1e-12 for value in deltas.values()),
        "losses": sum(value < -1e-12 for value in deltas.values()),
        "ties": sum(abs(value) <= 1e-12 for value in deltas.values()),
        "resets": resets,
        "late_success_risk": late_success_risk,
        "late_success_examples": late_success_examples,
        "per_game": deltas,
    }


def policy_family() -> list[tuple[int, int, str, float]]:
    policies = []
    for early in EARLY_THRESHOLDS:
        for feature, thresholds in (
            ("noop_hud20", (0.25, 0.30, 0.35)),
            ("noop_hud40", (0.25, 0.30)),
        ):
            for threshold in thresholds:
                policies.append((early, LATE_THRESHOLD, feature, threshold))
    return policies


def veto_policy_family() -> list[tuple[int, int, str, float]]:
    return [
        (
            120,
            LATE_THRESHOLD,
            "noop_hud20+unique_state20<=0.45",
            0.25,
        ),
        (
            120,
            LATE_THRESHOLD,
            "noop_hud20+unique_state20<=0.40",
            0.25,
        ),
        (
            120,
            LATE_THRESHOLD,
            (
                "noop_hud20+effective_change20<=0.60"
                "+unique_state20<=0.45"
            ),
            0.25,
        ),
    ]


def select_policy(
    grouped: dict[str, list[dict[str, Any]]],
    policies: Sequence[tuple[int, int, str, float]],
    *,
    games: Sequence[str],
) -> tuple[tuple[int, int, str, float], dict[str, Any]]:
    evaluated = []
    for policy in policies:
        result = evaluate_policy(grouped, policy, games=games)
        if result["losses"]:
            continue
        key = (
            result["minimum_game_delta"],
            result["mean_delta"],
            result["bootstrap_lower"],
            -result["late_success_risk"],
        )
        evaluated.append((key, policy, result))
    if not evaluated:
        raise RuntimeError("no policy satisfies the zero-training-loss gate")
    _key, policy, result = max(evaluated, key=lambda item: item[0])
    return policy, result


def select_veto_policy(
    grouped: dict[str, list[dict[str, Any]]],
    policies: Sequence[tuple[int, int, str, float]],
    *,
    games: Sequence[str],
) -> tuple[tuple[int, int, str, float], dict[str, Any]] | None:
    evaluated = []
    for policy in policies:
        result = evaluate_policy(grouped, policy, games=games)
        if result["losses"] or result["late_success_risk"]:
            continue
        key = (
            result["minimum_game_delta"],
            result["mean_delta"],
            result["bootstrap_lower"],
        )
        evaluated.append((key, policy, result))
    if not evaluated:
        return None
    _key, policy, result = max(evaluated, key=lambda item: item[0])
    return policy, result


def build_report(
    benchmark_path: Path = DEFAULT_BENCHMARK,
    environments_dir: Path = DEFAULT_ENVIRONMENTS,
) -> dict[str, Any]:
    grouped = replay_benchmark(benchmark_path, environments_dir)
    games = sorted(grouped)
    control_policy = (LATE_THRESHOLD, LATE_THRESHOLD, "none", 0.0)
    control = evaluate_policy(grouped, control_policy)
    policies = policy_family()
    selected_policy, selected = select_policy(
        grouped,
        policies,
        games=games,
    )
    heldout = {}
    selected_counts: dict[str, int] = defaultdict(int)
    for game in games:
        train = [value for value in games if value != game]
        policy, _train_result = select_policy(
            grouped,
            policies,
            games=train,
        )
        selected_counts[repr(policy)] += 1
        heldout[game] = evaluate_policy(
            grouped,
            policy,
            games=[game],
        )["mean_delta"]
    heldout_wins = sum(value > 1e-12 for value in heldout.values())
    heldout_losses = sum(value < -1e-12 for value in heldout.values())
    heldout_ties = sum(abs(value) <= 1e-12 for value in heldout.values())
    heldout_mean = statistics.mean(heldout.values())
    heldout_lower = _bootstrap_lower(
        {game: value for game, value in heldout.items()}
    )
    gain_over_control = (
        selected["mean_delta"] - control["mean_delta"]
    )
    checks = {
        "selected_has_no_all_data_game_loss": selected["losses"] == 0,
        "gain_over_pure_170_meets_mde": gain_over_control >= MDE_VS_CONTROL,
        "selected_bootstrap_lower_positive": (
            selected["bootstrap_lower"] > 0
        ),
        "no_leave_one_game_out_heldout_loss": heldout_losses == 0,
    }
    veto_policies = veto_policy_family()
    veto_candidates = []
    for policy in veto_policies:
        result = evaluate_policy(grouped, policy)
        veto_candidates.append(
            {
                "policy": policy,
                **{
                    key: value
                    for key, value in result.items()
                    if key != "per_game"
                },
            }
        )
    veto_selected_pair = select_veto_policy(
        grouped,
        veto_policies,
        games=games,
    )
    if veto_selected_pair is None:
        veto_audit = {
            "selected": None,
            "candidates": veto_candidates,
            "leave_one_game_out": None,
            "checks": {
                "eligible_policy_found": False,
            },
            "keep": False,
            "fallback": "noop_hud20-only staged retry",
        }
    else:
        veto_policy, veto_result = veto_selected_pair
        veto_heldout = {}
        veto_counts: dict[str, int] = defaultdict(int)
        fallbacks = 0
        for game in games:
            train = [value for value in games if value != game]
            train_pair = select_veto_policy(
                grouped,
                veto_policies,
                games=train,
            )
            if train_pair is None:
                fallbacks += 1
                veto_counts["fallback_noop_only"] += 1
                veto_heldout[game] = selected["per_game"][game]
                continue
            train_policy, _train_result = train_pair
            veto_counts[repr(train_policy)] += 1
            veto_heldout[game] = evaluate_policy(
                grouped,
                train_policy,
                games=[game],
            )["mean_delta"]
        veto_heldout_losses = sum(
            value < -1e-12 for value in veto_heldout.values()
        )
        veto_checks = {
            "eligible_policy_found": True,
            "zero_late_success_exposures": (
                veto_result["late_success_risk"] == 0
            ),
            "zero_all_data_game_losses": veto_result["losses"] == 0,
            "gain_over_pure_170_meets_mde": (
                veto_result["mean_delta"] - control["mean_delta"]
                >= MDE_VS_CONTROL
            ),
            "zero_leave_one_game_out_heldout_losses": (
                veto_heldout_losses == 0
            ),
            "selection_is_stable": (
                fallbacks == 0 and len(veto_counts) == 1
            ),
        }
        veto_audit = {
            "selected": {
                "policy": veto_policy,
                **{
                    key: value
                    for key, value in veto_result.items()
                    if key != "per_game"
                },
                "gain_over_pure_170": (
                    veto_result["mean_delta"] - control["mean_delta"]
                ),
            },
            "candidates": veto_candidates,
            "leave_one_game_out": {
                "selected_policy_counts": dict(veto_counts),
                "mean_delta": statistics.mean(veto_heldout.values()),
                "bootstrap_lower": _bootstrap_lower(veto_heldout),
                "wins": sum(
                    value > 1e-12 for value in veto_heldout.values()
                ),
                "losses": veto_heldout_losses,
                "ties": sum(
                    abs(value) <= 1e-12
                    for value in veto_heldout.values()
                ),
            },
            "checks": veto_checks,
            "keep": all(veto_checks.values()),
            "fallback": "noop_hud20-only staged retry",
        }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "benchmark": str(benchmark_path),
            "environments_dir": str(environments_dir),
            "games": len(games),
            "runs": sum(len(runs) for runs in grouped.values()),
        },
        "evaluation_semantics": {
            "checkpoint": (
                "first observed model-turn boundary at or after the action "
                "threshold"
            ),
            "feature_window": (
                "latest 20 settled action effects at that actual boundary"
            ),
            "reset_cost": "actual boundary action count",
            "second_attempt": "independent pass proxy",
        },
        "control": {
            "policy": control_policy,
            **control,
        },
        "selected": {
            "policy": selected_policy,
            **selected,
        },
        "gain_over_pure_170": gain_over_control,
        "leave_one_game_out": {
            "selected_policy_counts": dict(selected_counts),
            "mean_delta": heldout_mean,
            "bootstrap_lower": heldout_lower,
            "wins": heldout_wins,
            "losses": heldout_losses,
            "ties": heldout_ties,
            "per_game": heldout,
        },
        "checks": checks,
        "keep": all(checks.values()),
        "state_veto": veto_audit,
        "claim_boundary": (
            "Offline independent-pass proxy at deployable model-turn "
            "boundaries. A same-context RESET remains unobserved and this is "
            "not a hidden-score estimate."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    control = report["control"]
    selected = report["selected"]
    heldout = report["leave_one_game_out"]
    lines = [
        "# ARC3 Staged Retry Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "Checkpoint semantics: first observed model-turn boundary at or after "
        "the threshold, with the latest 20 settled effects at that boundary.",
        "",
        "## Global selection",
        "",
        f"- Control policy: `{control['policy']}`",
        f"- Selected policy: `{selected['policy']}`",
        f"- Control mean delta: `{control['mean_delta']:+.4f}`",
        f"- Selected mean delta: `{selected['mean_delta']:+.4f}`",
        f"- Gain over pure 170: "
        f"`{report['gain_over_pure_170']:+.4f}`",
        f"- Selected W/L/T: "
        f"`{selected['wins']}/{selected['losses']}/{selected['ties']}`",
        f"- Selected minimum game delta: "
        f"`{selected['minimum_game_delta']:+.4f}`",
        f"- Selected bootstrap lower: "
        f"`{selected['bootstrap_lower']:+.4f}`",
        f"- Late-success exposures: `{selected['late_success_risk']}`",
        "",
        "## Leave-one-game-out",
        "",
        f"- Held-out mean delta: `{heldout['mean_delta']:+.4f}`",
        f"- Held-out W/L/T: "
        f"`{heldout['wins']}/{heldout['losses']}/{heldout['ties']}`",
        f"- Held-out bootstrap lower: `{heldout['bootstrap_lower']:+.4f}`",
        "",
        "## Decision",
        "",
        f"Keep staged retry: `{report['keep']}`",
        "",
        "```json",
        json.dumps(report["checks"], indent=2, sort_keys=True),
        "```",
        "",
    ]
    veto = report["state_veto"]
    lines.extend(
        [
            "## State-diversity veto",
            "",
            "| Policy | Mean delta | W/L/T | Late exposure | "
            "Bootstrap lower |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for row in veto["candidates"]:
        lines.append(
            f"| `{row['policy'][2]}` | {row['mean_delta']:+.4f} | "
            f"{row['wins']}/{row['losses']}/{row['ties']} | "
            f"{row['late_success_risk']} | "
            f"{row['bootstrap_lower']:+.4f} |"
        )
    lines.extend(
        [
            "",
            f"Keep state veto: `{veto['keep']}`",
            f"Fallback: {veto['fallback']}",
            "",
        ]
    )
    if veto["leave_one_game_out"] is not None:
        loo = veto["leave_one_game_out"]
        lines.extend(
            [
                f"- Veto LOO mean: `{loo['mean_delta']:+.4f}`",
                f"- Veto LOO W/L/T: "
                f"`{loo['wins']}/{loo['losses']}/{loo['ties']}`",
                f"- Veto LOO bootstrap lower: "
                f"`{loo['bootstrap_lower']:+.4f}`",
                f"- Selected policy counts: "
                f"`{json.dumps(loo['selected_policy_counts'], sort_keys=True)}`",
                "",
            ]
        )
    if selected.get("late_success_examples"):
        lines.extend(
            [
                "## Late-success exposures",
                "",
                "| Game | Run | L1 actions | Early trigger | noop20 | "
                "noop40 | effective20 | unique20 |",
                "|---|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for row in selected["late_success_examples"]:
            features = row["features"]
            lines.append(
                f"| {row['game']} | {row['run_index']} | "
                f"{row['level1_actions']} | "
                f"{row['early_trigger_actions']} | "
                f"{features.get('noop_hud20', 0.0):.3f} | "
                f"{features.get('noop_hud40', 0.0):.3f} | "
                f"{features.get('effective_change20', 0.0):.3f} | "
                f"{features.get('unique_state20', 0.0):.3f} |"
            )
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--markdown", type=Path, default=DEFAULT_MARKDOWN)
    args = parser.parse_args()
    report = build_report()
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "control": report["control"]["mean_delta"],
                "selected_policy": report["selected"]["policy"],
                "selected": report["selected"]["mean_delta"],
                "gain_over_pure_170": report["gain_over_pure_170"],
                "leave_one_game_out": {
                    key: value
                    for key, value in report["leave_one_game_out"].items()
                    if key != "per_game"
                },
                "checks": report["checks"],
                "keep": report["keep"],
                "state_veto": {
                    "selected": report["state_veto"]["selected"],
                    "leave_one_game_out": report["state_veto"][
                        "leave_one_game_out"
                    ],
                    "checks": report["state_veto"]["checks"],
                    "keep": report["state_veto"]["keep"],
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
