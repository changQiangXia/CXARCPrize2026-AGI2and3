"""Replay public ARC-AGI-3 action histories and audit first divergence.

This script requires the isolated Kaggle Python environment because it imports
the official ``arc_agi`` and ``arcengine`` wheels. The replay is exact public
environment reconstruction, not a model run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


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
ARC_RUNTIME = (
    ROOT
    / "external"
    / "arc-agi-parametric-25"
    / ".venv"
    / "lib"
    / "python3.12"
    / "site-packages"
)
DEFAULT_JSON = ROOT / "research" / "ARC3_STATE_ALIGNMENT_AUDIT.json"
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_STATE_ALIGNMENT_AUDIT_20261025.md"
)
BOOTSTRAP_SEED = 20261025
BOOTSTRAP_REPLICATES = 5000


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def state_hash(frame: Any) -> str:
    value = np.asarray(frame, dtype=np.int16)
    interior = value if min(value.shape) <= 2 else value[1:-1, 1:-1]
    return hashlib.blake2b(
        np.ascontiguousarray(interior).tobytes(),
        digest_size=12,
    ).hexdigest()


def action_signature(action: dict[str, Any]) -> str:
    data = json.dumps(
        action.get("data") or {},
        sort_keys=True,
        separators=(",", ":"),
    )
    return f"{action.get('id')}:{data}"


def action_type(signature: str) -> str:
    return signature.split(":", 1)[0]


def transition_effect(previous: Any, current: Any) -> str:
    before = np.asarray(previous, dtype=np.int16)
    after = np.asarray(current, dtype=np.int16)
    if before.shape != after.shape:
        return "shape_change"
    changed = before != after
    changed_count = int(changed.sum())
    if not changed_count:
        return "noop"
    border = np.zeros_like(changed, dtype=bool)
    border[0, :] = True
    border[-1, :] = True
    border[:, 0] = True
    border[:, -1] = True
    if not (changed & ~border).any():
        return "border_only"
    if changed_count > changed.size // 4:
        return "global_change"
    return "local_change"


def checkpoint_features(
    states: list[str],
    effects: list[str],
    actions: list[str],
) -> dict[str, float | int]:
    if len(actions) < 140:
        raise ValueError("checkpoint requires at least 140 actions")
    recent_effects20 = effects[:140][-20:]
    recent_effects40 = effects[:140][-40:]
    recent_states = states[:141][-20:]
    recent_actions = actions[:140][-20:]

    def effect_rate(window: list[str], labels: set[str]) -> float:
        return (
            sum(value in labels for value in window) / len(window)
            if window
            else 0.0
        )

    cycle_depth = 0
    for period in (1, 2, 3, 4):
        depth = 0
        index = len(states[:141]) - 1
        while (
            index - period >= 0
            and states[index] == states[index - period]
        ):
            depth += 1
            index -= 1
        cycle_depth = max(cycle_depth, depth)
    return {
        "noop_hud20": effect_rate(
            recent_effects20,
            {"noop", "border_only"},
        ),
        "noop_hud40": effect_rate(
            recent_effects40,
            {"noop", "border_only"},
        ),
        "effective_change20": effect_rate(
            recent_effects20,
            {"local_change", "global_change"},
        ),
        "effective_change40": effect_rate(
            recent_effects40,
            {"local_change", "global_change"},
        ),
        "unique_state20": len(set(recent_states))
        / len(recent_states),
        "repeat_action20": sum(
            recent_actions[index] == recent_actions[index - 1]
            for index in range(1, len(recent_actions))
        )
        / max(1, len(recent_actions) - 1),
        "cycle_depth": cycle_depth,
    }


def _mean(values: list[float]) -> float:
    return statistics.mean(values) if values else 0.0


def _bootstrap_lower(values_by_game: dict[str, float]) -> float:
    values = np.asarray(
        [values_by_game[game] for game in sorted(values_by_game)],
        dtype=float,
    )
    if not len(values):
        return 0.0
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    samples = np.empty(BOOTSTRAP_REPLICATES, dtype=float)
    for index in range(BOOTSTRAP_REPLICATES):
        samples[index] = values[
            rng.integers(0, len(values), len(values))
        ].mean()
    return float(np.quantile(samples, 0.025))


def analyze_traces(traces: list[dict[str, Any]]) -> dict[str, Any]:
    successes = [trace for trace in traces if trace["completed"]]
    failures = [trace for trace in traces if not trace["completed"]]
    success_state_actions: dict[str, Counter[str]] = defaultdict(Counter)
    context_lengths = (0, 1, 2, 3, 4)
    context_actions = {
        length: defaultdict(Counter) for length in context_lengths
    }
    for trace in successes:
        for index, action in enumerate(trace["actions"]):
            state = trace["states"][index]
            success_state_actions[state][action] += 1
            for length in context_lengths:
                context = tuple(
                    trace["actions"][max(0, index - length) : index]
                )
                context_actions[length][(state, context)][action] += 1

    context_metrics = {}
    for length in context_lengths:
        relevant = {
            key: counter
            for key, counter in context_actions[length].items()
            if sum(counter.values()) >= 2
        }
        context_metrics[str(length)] = {
            "unique_contexts": len(context_actions[length]),
            "repeat_contexts": len(relevant),
            "mean_repeat_support": _mean(
                [sum(counter.values()) for counter in relevant.values()]
            ),
            "winner_action_unanimous_rate": (
                sum(len(counter) == 1 for counter in relevant.values())
                / len(relevant)
                if relevant
                else 0.0
            ),
        }

    pairs = []
    for success in successes:
        for failure in failures:
            if success["start"] != failure["start"]:
                continue
            success_states = success["states"]
            failure_states = failure["states"]
            prefix = 0
            for success_state, failure_state in zip(
                success_states,
                failure_states,
                strict=False,
            ):
                if success_state != failure_state:
                    break
                prefix += 1
            action_index = prefix - 1
            if action_index >= min(
                len(success["actions"]),
                len(failure["actions"]),
            ):
                continue
            success_action = success["actions"][action_index]
            failure_action = failure["actions"][action_index]
            action_counts = success_state_actions[
                success_states[action_index]
            ]
            pair_context = {}
            for length in context_lengths:
                context = tuple(
                    success["actions"][
                        max(0, action_index - length) : action_index
                    ]
                )
                counts = context_actions[length][
                    (success_states[action_index], context)
                ]
                pair_context[str(length)] = {
                    "support": sum(counts.values()),
                    "winner_action_unanimous": len(counts) == 1,
                    "failure_action_also_winning": (
                        counts[failure_action] > 0
                    ),
                }
            winner_support = action_counts[success_action]
            total_support = sum(action_counts.values())
            context4_counts = context_actions[4][
                (
                    success_states[action_index],
                    tuple(
                        success["actions"][
                            max(0, action_index - 4) : action_index
                        ]
                    ),
                )
            ]
            high_confidence_state_pair = bool(
                total_support >= 2
                and len(action_counts) == 1
                and action_counts[failure_action] == 0
            )
            high_confidence_context4_pair = bool(
                sum(context4_counts.values()) >= 2
                and len(context4_counts) == 1
                and context4_counts[failure_action] == 0
            )
            pairs.append(
                {
                    "shared_actions_before_divergence": action_index,
                    "divergence_state": success_states[action_index],
                    "success_action": success_action,
                    "failure_action": failure_action,
                    "same_action_signature": (
                        success_action == failure_action
                    ),
                    "same_action_type": (
                        action_type(success_action)
                        == action_type(failure_action)
                    ),
                    "failure_later_tries_winning_type": (
                        action_type(success_action)
                        in {
                            action_type(action)
                            for action in failure["actions"][
                                action_index + 1 :
                            ]
                        }
                    ),
                    "success_later_tries_failure_type": (
                        action_type(failure_action)
                        in {
                            action_type(action)
                            for action in success["actions"][
                                action_index + 1 :
                            ]
                        }
                    ),
                    "winner_action_support": winner_support,
                    "state_winner_observations": total_support,
                    "winner_action_unanimous": len(action_counts) == 1,
                    "winner_action_support_share": (
                        winner_support / total_support
                        if total_support
                        else 0.0
                    ),
                    "failure_action_also_winning": (
                        action_counts[failure_action] > 0
                    ),
                    "context_support": pair_context,
                    "high_confidence_state_pair": (
                        high_confidence_state_pair
                    ),
                    "high_confidence_context4_pair": (
                        high_confidence_context4_pair
                    ),
                }
            )

    prefixes = [
        pair["shared_actions_before_divergence"] for pair in pairs
    ]
    unique_states: dict[str, dict[str, Any]] = {}
    for pair in pairs:
        unique_states.setdefault(
            pair["divergence_state"],
            pair,
        )
    return {
        "runs": len(traces),
        "successful_runs": len(successes),
        "failed_runs": len(failures),
        "level1_start_present": bool(successes and failures),
        "matched_pairs": len(pairs),
        "divergence_pairs": len(pairs),
        "same_action_type_pairs": sum(
            pair["same_action_type"] for pair in pairs
        ),
        "failure_later_tries_winning_type_pairs": sum(
            pair["failure_later_tries_winning_type"]
            for pair in pairs
        ),
        "failure_later_tries_winning_type_rate": (
            sum(
                pair["failure_later_tries_winning_type"]
                for pair in pairs
            )
            / len(pairs)
            if pairs
            else 0.0
        ),
        "within_2_actions": sum(prefix <= 2 for prefix in prefixes),
        "within_8_actions": sum(prefix <= 8 for prefix in prefixes),
        "within_8_actions_rate": (
            sum(prefix <= 8 for prefix in prefixes) / len(pairs)
            if pairs
            else 0.0
        ),
        "prefix_actions_mean": _mean(prefixes),
        "prefix_actions_median": (
            statistics.median(prefixes) if prefixes else None
        ),
        "prefix_actions_p95": (
            float(np.quantile(prefixes, 0.95)) if prefixes else None
        ),
        "unique_divergence_states": len(unique_states),
        "unique_state_winner_unanimous_rate": (
            sum(
                pair["winner_action_unanimous"]
                for pair in unique_states.values()
            )
            / len(unique_states)
            if unique_states
            else 0.0
        ),
        "unique_state_failure_action_also_winning_rate": (
            sum(
                pair["failure_action_also_winning"]
                for pair in unique_states.values()
            )
            / len(unique_states)
            if unique_states
            else 0.0
        ),
        "unique_state_mean_winner_support_share": _mean(
            [
                pair["winner_action_support_share"]
                for pair in unique_states.values()
            ]
        ),
        "context_support": context_metrics,
        "pair_context_winner_unanimous_rate": {
            str(length): (
                sum(
                    pair["context_support"][str(length)][
                        "winner_action_unanimous"
                    ]
                    for pair in pairs
                )
                / len(pairs)
                if pairs
                else 0.0
            )
            for length in context_lengths
        },
        "pair_context_failure_action_also_winning_rate": {
            str(length): (
                sum(
                    pair["context_support"][str(length)][
                        "failure_action_also_winning"
                    ]
                    for pair in pairs
                )
                / len(pairs)
                if pairs
                else 0.0
            )
            for length in context_lengths
        },
        "high_confidence_state_pairs": sum(
            pair["high_confidence_state_pair"] for pair in pairs
        ),
        "high_confidence_context4_pairs": sum(
            pair["high_confidence_context4_pair"] for pair in pairs
        ),
    }


def aggregate_game_summaries(
    game_summaries: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    decision_games = {
        game: row
        for game, row in game_summaries.items()
        if row["divergence_pairs"] > 0
    }
    total_pairs = sum(
        row["divergence_pairs"] for row in decision_games.values()
    )
    total_within8 = sum(
        row["within_8_actions"] for row in decision_games.values()
    )
    total_later_type = sum(
        row["failure_later_tries_winning_type_pairs"]
        for row in decision_games.values()
    )
    within8_by_game = {
        game: row["within_8_actions_rate"]
        for game, row in decision_games.items()
    }
    later_type_by_game = {
        game: row["failure_later_tries_winning_type_rate"]
        for game, row in decision_games.items()
    }
    context_aggregate = {}
    for length in (0, 1, 2, 3, 4):
        key = str(length)
        context_aggregate[key] = {
            "unique_contexts": sum(
                row["context_support"][key]["unique_contexts"]
                for row in decision_games.values()
            ),
            "repeat_contexts": sum(
                row["context_support"][key]["repeat_contexts"]
                for row in decision_games.values()
            ),
            "repeat_context_winner_unanimous_macro_mean": _mean(
                [
                    row["context_support"][key][
                        "winner_action_unanimous_rate"
                    ]
                    for row in decision_games.values()
                ]
            ),
            "pair_context_winner_unanimous_macro_mean": _mean(
                [
                    row["pair_context_winner_unanimous_rate"][key]
                    for row in decision_games.values()
                ]
            ),
            "pair_context_failure_action_also_winning_macro_mean": _mean(
                [
                    row[
                        "pair_context_failure_action_also_winning_rate"
                    ][key]
                    for row in decision_games.values()
                ]
            ),
        }
    return {
        "games_replayed": len(game_summaries),
        "games_with_success_and_failure": len(decision_games),
        "success_only_games": sorted(
            game
            for game, row in game_summaries.items()
            if row["successful_runs"] and not row["failed_runs"]
        ),
        "failure_only_games": sorted(
            game
            for game, row in game_summaries.items()
            if row["failed_runs"] and not row["successful_runs"]
        ),
        "matched_pairs": sum(
            row["matched_pairs"] for row in game_summaries.values()
        ),
        "divergence_pairs": total_pairs,
        "within_2_actions": sum(
            row["within_2_actions"] for row in decision_games.values()
        ),
        "within_8_actions": total_within8,
        "within_8_actions_micro_rate": (
            total_within8 / total_pairs if total_pairs else 0.0
        ),
        "within_8_actions_macro_mean": _mean(
            list(within8_by_game.values())
        ),
        "within_8_actions_game_bootstrap_lower": _bootstrap_lower(
            within8_by_game
        ),
        "failure_later_tries_winning_type_pairs": total_later_type,
        "failure_later_tries_winning_type_micro_rate": (
            total_later_type / total_pairs if total_pairs else 0.0
        ),
        "failure_later_tries_winning_type_macro_mean": _mean(
            list(later_type_by_game.values())
        ),
        "failure_later_tries_winning_type_game_bootstrap_lower": (
            _bootstrap_lower(later_type_by_game)
        ),
        "unique_divergence_states": sum(
            row["unique_divergence_states"]
            for row in decision_games.values()
        ),
        "unique_state_winner_unanimous_macro_mean": _mean(
            [
                row["unique_state_winner_unanimous_rate"]
                for row in decision_games.values()
            ]
        ),
        "unique_state_failure_action_also_winning_macro_mean": _mean(
            [
                row[
                    "unique_state_failure_action_also_winning_rate"
                ]
                for row in decision_games.values()
            ]
        ),
        "context_support": context_aggregate,
        "high_confidence_state_pairs": sum(
            row.get("high_confidence_state_pairs", 0)
            for row in decision_games.values()
        ),
        "high_confidence_context4_pairs": sum(
            row.get("high_confidence_context4_pairs", 0)
            for row in decision_games.values()
        ),
        "games_with_high_confidence_context4": sum(
            row.get("high_confidence_context4_pairs", 0) > 0
            for row in decision_games.values()
        ),
    }


def _runtime_imports() -> tuple[Any, Any, Any, Any]:
    site_packages = str(ARC_RUNTIME)
    import sys

    if site_packages not in sys.path:
        sys.path.insert(0, site_packages)
    from arc_agi import Arcade, OperationMode
    from arcengine import ActionInput, GameAction

    return Arcade, OperationMode, ActionInput, GameAction


def replay_benchmark(
    benchmark_path: Path = DEFAULT_BENCHMARK,
    environments_dir: Path = DEFAULT_ENVIRONMENTS,
) -> dict[str, Any]:
    logging.disable(logging.CRITICAL)
    Arcade, OperationMode, ActionInput, GameAction = _runtime_imports()
    payload = json.loads(benchmark_path.read_text(encoding="utf-8"))
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in payload.get("game_runs", []):
        grouped[str(run["game_id"])].append(run)
    arcade = Arcade(
        operation_mode=OperationMode.OFFLINE,
        environments_dir=str(environments_dir),
    )
    game_summaries = {}
    run_records = []
    replay_errors = []
    for game_id, runs in sorted(grouped.items()):
        scorecard = arcade.open_scorecard()
        env = arcade.make(game_id, scorecard_id=scorecard)
        game_class = env._game_class
        arcade.close_scorecard(scorecard)
        traces = []
        for run_index, run in enumerate(runs):
            game = game_class()
            observation = game.perform_action(
                ActionInput(id=GameAction.RESET),
                raw=True,
            )
            states = [state_hash(observation.frame[-1])]
            actions = []
            effects = []
            previous_frame = observation.frame[-1].copy()
            completed = False
            for history in run.get("history") or []:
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
                    break
            expected = int(run.get("levels_completed") or 0) >= 1
            if completed != expected:
                replay_errors.append(
                    {
                        "game_id": game_id,
                        "run_index": run_index,
                        "expected_level1_completed": expected,
                        "replayed_level1_completed": completed,
                        "replayed_final_levels": (
                            observation.levels_completed
                        ),
                        "expected_final_levels": run.get(
                            "levels_completed"
                        ),
                    }
                )
            traces.append(
                {
                    "completed": completed,
                    "start": states[0],
                    "states": states,
                    "actions": actions,
                }
            )
            reached_140 = len(actions) >= 140 and (
                not completed or len(actions) > 140
            )
            run_records.append(
                {
                    "game_id": game_id,
                    "game": game_id.split("-")[0],
                    "run_index": run_index,
                    "level1_actions": len(actions),
                    "level1_completed": completed,
                    "late_success": completed and len(actions) > 140,
                    "reached_140_before_completion": reached_140,
                    "checkpoint_features": (
                        checkpoint_features(states, effects, actions)
                        if reached_140
                        else None
                    ),
                }
            )
        game_summaries[game_id.split("-")[0]] = analyze_traces(traces)
    return {
        "game_summaries": game_summaries,
        "run_records": run_records,
        "replay_errors": replay_errors,
    }


def build_report(
    benchmark_path: Path = DEFAULT_BENCHMARK,
    environments_dir: Path = DEFAULT_ENVIRONMENTS,
) -> dict[str, Any]:
    replayed = replay_benchmark(benchmark_path, environments_dir)
    aggregate = aggregate_game_summaries(
        replayed["game_summaries"]
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "benchmark": str(benchmark_path),
            "benchmark_sha256": sha256(benchmark_path),
            "environments_dir": str(environments_dir),
        },
        "claim_boundary": (
            "Exact replay of public first-level action prefixes through the "
            "official public game engines. The audit validates the binary "
            "level-1 outcome, describes success/failure divergence, and "
            "counts exact visible-state action support. It is not a model "
            "intervention and does not estimate hidden score."
        ),
        "aggregate": aggregate,
        "games": replayed["game_summaries"],
        "runs": replayed["run_records"],
        "replay_errors": replayed["replay_errors"],
        "replay_valid": not replayed["replay_errors"],
        "decision": {
            "fork_at_8_is_earliest_trigger": False,
            "add_more_early_probes": False,
            "retain_fork_as_matched_hypothesis": True,
            "reason": (
                "Most matched success/failure trajectories diverge within the "
                "first few actions. Failure trajectories almost always try "
                "the winning action type later, so action-type repetition "
                "alone is not a useful trigger and action 8 is not the first "
                "observable decision boundary. The current matched dev arm "
                "may test fork as implemented, but no additional early forks "
                "or action-type heuristics should be stacked. Adding the "
                "previous four exact actions raises pair-level winner "
                "unanimity only to 38.9% and leaves the failure action also "
                "winning in 43.0% of pairs. Context helps but remains too "
                "fragmented and ambiguous for a public-state dictionary "
                "promotion. Only 104 strict state-plus-four-action preference "
                "pairs survive, and they cover 10 games with three games "
                "contributing most examples. Do not start preference "
                "fine-tuning from this set; it can serve only as a diagnostic "
                "slice until substantially broader game-disjoint data is "
                "available."
            ),
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    aggregate = report["aggregate"]
    significant_games = [
        (game, row)
        for game, row in report["games"].items()
        if row["divergence_pairs"] > 0
    ]
    lines = [
        "# ARC-AGI-3 State Alignment Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "## Replay validation",
        "",
        f"- Games: `{aggregate['games_replayed']}`",
        f"- Replay errors: `{len(report['replay_errors'])}`",
        f"- Games with both level-1 success and failure: "
        f"`{aggregate['games_with_success_and_failure']}`",
        f"- Success-only games: `{aggregate['success_only_games']}`",
        f"- Failure-only games: `{aggregate['failure_only_games']}`",
        "",
        "## First divergence",
        "",
        f"- Matched success/failure pairs: "
        f"`{aggregate['matched_pairs']}`",
        f"- Divergence pairs: `{aggregate['divergence_pairs']}`",
        f"- Diverged within 2 actions: "
        f"`{aggregate['within_2_actions']}`",
        f"- Diverged within 8 actions: "
        f"`{aggregate['within_8_actions']}` "
        f"({aggregate['within_8_actions_micro_rate']:.1%})",
        f"- Game-cluster lower bound for within-8 rate: "
        f"`{aggregate['within_8_actions_game_bootstrap_lower']:.1%}`",
        f"- Failure later tried winning action type: "
        f"`{aggregate['failure_later_tries_winning_type_pairs']}` / "
        f"`{aggregate['divergence_pairs']}` "
        f"({aggregate['failure_later_tries_winning_type_micro_rate']:.1%})",
        f"- Game-cluster lower bound: "
        f"`{aggregate['failure_later_tries_winning_type_game_bootstrap_lower']:.1%}`",
        "",
        "| Game | Success | Fail | Pairs | Median shared actions | "
        "Within 8 | Same action type | Failure later type |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for game, row in significant_games:
        lines.append(
            f"| `{game}` | {row['successful_runs']} | "
            f"{row['failed_runs']} | {row['divergence_pairs']} | "
            f"{row['prefix_actions_median']} | "
            f"{row['within_8_actions_rate']:.1%} | "
            f"{row['same_action_type_pairs']}/"
            f"{row['divergence_pairs']} | "
            f"{row['failure_later_tries_winning_type_pairs']}/"
            f"{row['divergence_pairs']} |"
        )
    lines.extend(
        [
            "",
            "## Exact state support",
            "",
            "At each divergence state, action support was counted across "
            "successful traces for the same game.",
            "",
            f"- Unique divergence states: "
            f"`{aggregate['unique_divergence_states']}`",
            f"- Macro share with a unanimous winner action: "
            f"`{aggregate['unique_state_winner_unanimous_macro_mean']:.1%}`",
            f"- Macro share where the failure action was also observed as a "
            f"winning action at that exact state: "
            f"`{aggregate['unique_state_failure_action_also_winning_macro_mean']:.1%}`",
            "",
            "## State plus action context",
            "",
            "The same state was re-keyed with the previous 0–4 exact actions.",
            "",
            "| Context actions | Repeat contexts | Repeat-context unanimity | "
            "Pair unanimity | Failure action also winning |",
            "|---:|---:|---:|---:|---:|",
        ]
    )
    for length in ("0", "1", "2", "3", "4"):
        row = aggregate["context_support"][length]
        lines.append(
            f"| {length} | {row['repeat_contexts']} | "
            f"{row['repeat_context_winner_unanimous_macro_mean']:.1%} | "
            f"{row['pair_context_winner_unanimous_macro_mean']:.1%} | "
            f"{row['pair_context_failure_action_also_winning_macro_mean']:.1%} |"
        )
    lines.extend(
        [
            "",
            f"- Strict state-only preference pairs: "
            f"`{aggregate['high_confidence_state_pairs']}`",
            f"- Strict state-plus-4-action preference pairs: "
            f"`{aggregate['high_confidence_context4_pairs']}` across "
            f"`{aggregate['games_with_high_confidence_context4']}` games",
            "",
            "## Decision",
            "",
            report["decision"]["reason"],
            "",
            "Action 8 remains only a matched-arm hypothesis. This audit does "
            "not justify adding another fork, a generic action-type repeat "
            "rule, or a game-specific public-state lookup.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument(
        "--environments",
        type=Path,
        default=DEFAULT_ENVIRONMENTS,
    )
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = build_report(args.benchmark, args.environments)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.parent.mkdir(parents=True, exist_ok=True)
    args.output_markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["aggregate"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
