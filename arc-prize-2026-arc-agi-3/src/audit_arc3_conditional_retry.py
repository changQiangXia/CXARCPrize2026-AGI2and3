"""Audit conditional gates for the one-shot level-1 retry.

The public benchmark contains 20 independent passes for 25 games, but only
one pass per game has a visible event stream. This script keeps those evidence
surfaces separate:

* action-history gates can be evaluated on every triggerable pass;
* visible-effect gates can only be measured on pass-0 games that actually
  reach action 140 while still on level 1.

The result is exploratory. It does not establish a hidden-score gain.
"""

from __future__ import annotations

import hashlib
import json
import random
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK = (
    ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
)
DEFAULT_EVENTS = ROOT / "external" / "tufa_duck_example_run" / "events"
DEFAULT_JSON = ROOT / "research" / "ARC3_CONDITIONAL_RETRY_AUDIT.json"
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_CONDITIONAL_RETRY_AUDIT_20261025.md"
)
THRESHOLD = 140
WINDOW = 20
BOOTSTRAP_SEED = 20261025
BOOTSTRAP_ITERATIONS = 5000


def _bootstrap_lower(values_by_game: dict[str, float]) -> float:
    games = sorted(values_by_game)
    rng = random.Random(BOOTSTRAP_SEED)
    estimates = []
    for _ in range(BOOTSTRAP_ITERATIONS):
        selected = [rng.choice(games) for _ in games]
        estimates.append(
            statistics.mean(values_by_game[game] for game in selected)
        )
    estimates.sort()
    return estimates[int(0.025 * (len(estimates) - 1))]


def _level_score(human_actions: float, cost: float) -> float:
    return min(115.0, (human_actions / max(1.0, cost)) ** 2 * 100.0)


def _action_signature(row: dict[str, Any]) -> str:
    action = row.get("action") or {}
    data = action.get("data") or {}
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return f"{action.get('id')}:{payload}"


def _repeat_rate(signatures: list[str]) -> float:
    if len(signatures) < 2:
        return 0.0
    return sum(
        signatures[index] == signatures[index - 1]
        for index in range(1, len(signatures))
    ) / (len(signatures) - 1)


def _longest_repeat(signatures: list[str]) -> int:
    if not signatures:
        return 0
    longest = 1
    current = 1
    for index in range(1, len(signatures)):
        current = (
            current + 1
            if signatures[index] == signatures[index - 1]
            else 1
        )
        longest = max(longest, current)
    return longest


def action_history_features(run: dict[str, Any]) -> dict[str, Any]:
    """Extract only features available from the recorded action stream."""

    history = list(run.get("history") or [])[:THRESHOLD]
    signatures = [_action_signature(row) for row in history]
    recent20 = signatures[-WINDOW:]
    recent40 = signatures[-2 * WINDOW :]
    token_rows = history[-WINDOW:]
    return {
        "history_actions": len(history),
        "repeat20": _repeat_rate(recent20),
        "repeat40": _repeat_rate(recent40),
        "unique20": (
            len(set(recent20)) / len(recent20) if recent20 else 0.0
        ),
        "unique40": (
            len(set(recent40)) / len(recent40) if recent40 else 0.0
        ),
        "longest20": _longest_repeat(recent20),
        "zero_token20": (
            sum(
                int(row.get("generated_tokens") or 0) == 0
                for row in token_rows
            )
            / len(token_rows)
            if token_rows
            else 0.0
        ),
    }


def _visible_effect(previous: np.ndarray, current: np.ndarray) -> str:
    if previous.shape != current.shape:
        return "shape_change"
    changed = previous != current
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


def _interior_hash(grid: Any) -> str:
    value = np.asarray(grid, dtype=np.int16)
    interior = value if min(value.shape) <= 2 else value[1:-1, 1:-1]
    return hashlib.blake2b(
        np.ascontiguousarray(interior).tobytes(),
        digest_size=8,
    ).hexdigest()


def trace_features(path: Path) -> dict[str, Any]:
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    initial = next(
        (row for row in rows if row.get("type") == "initial"),
        None,
    )
    actions = [
        row
        for row in rows
        if row.get("type") == "action"
        and int(row.get("action_num") or 0) <= THRESHOLD
    ]
    if initial is None or not actions:
        return {
            "observed_at_threshold": False,
            "actions_to_threshold": len(actions),
        }
    previous = np.asarray(initial["board"], dtype=np.int16)
    effects = []
    hashes = []
    for row in actions:
        current = np.asarray(row["board"], dtype=np.int16)
        effects.append(_visible_effect(previous, current))
        hashes.append(_interior_hash(current))
        previous = current
    observed = bool(
        int(actions[-1].get("action_num") or 0) == THRESHOLD
        and int(actions[-1].get("level") or 1) == 1
        and not actions[-1].get("level_completed")
    )

    def rate(window: int, labels: set[str]) -> float:
        values = effects[-window:]
        return (
            sum(value in labels for value in values) / len(values)
            if values
            else 0.0
        )

    cycle_depth = 0
    for period in (1, 2, 3, 4):
        depth = 0
        index = len(hashes) - 1
        while (
            index - period >= 0
            and hashes[index] == hashes[index - period]
        ):
            depth += 1
            index -= 1
        cycle_depth = max(cycle_depth, depth)
    return {
        "observed_at_threshold": observed,
        "actions_to_threshold": len(actions),
        "noop_hud20": rate(20, {"noop", "border_only"}),
        "noop_hud40": rate(40, {"noop", "border_only"}),
        "effective_change20": rate(
            20,
            {"local_change", "global_change"},
        ),
        "effective_change40": rate(
            40,
            {"local_change", "global_change"},
        ),
        "cycle_depth": cycle_depth,
    }


def _second_attempt_scores(
    runs: list[dict[str, Any]],
    human_actions: float,
) -> tuple[list[float], float]:
    scores = []
    successes = 0
    for run in runs:
        actions = run.get("actions_per_level") or []
        completed = (
            int(run.get("levels_completed") or 0) >= 1 and actions
        )
        cost = float(actions[0]) if completed else None
        if cost is not None and cost <= THRESHOLD:
            scores.append(
                _level_score(human_actions, THRESHOLD + 1.0 + cost)
            )
            successes += 1
        else:
            scores.append(0.0)
    return scores, successes / len(runs) if runs else 0.0


def _evaluate_gate(
    grouped: dict[str, list[dict[str, Any]]],
    gate: Callable[[str, dict[str, Any], dict[str, Any]], bool],
) -> dict[str, Any]:
    deltas: dict[str, float] = {}
    trigger_count = 0
    gated_count = 0
    retained_late_successes = 0
    retained_failures = 0
    for game, runs in grouped.items():
        human_actions = (
            float(runs[0]["base_actions_per_level"][0])
            if runs and runs[0].get("base_actions_per_level")
            else 25.0
        )
        second_scores, _ = _second_attempt_scores(runs, human_actions)
        second_score = statistics.mean(second_scores)
        single_scores = []
        policy_scores = []
        for run in runs:
            actions = run.get("actions_per_level") or []
            completed = (
                int(run.get("levels_completed") or 0) >= 1 and actions
            )
            first_cost = float(actions[0]) if completed else None
            level_actions = float(actions[0]) if actions else 0.0
            single_score = (
                _level_score(human_actions, first_cost)
                if first_cost is not None
                else 0.0
            )
            single_scores.append(single_score)
            if first_cost is not None and first_cost <= THRESHOLD:
                policy_scores.append(single_score)
                continue
            if level_actions < THRESHOLD:
                policy_scores.append(single_score)
                continue
            trigger_count += 1
            features = action_history_features(run)
            trace = {
                "observed_at_threshold": False,
                "noop_hud20": 0.0,
                "noop_hud40": 0.0,
                "effective_change20": 0.0,
                "effective_change40": 0.0,
                "cycle_depth": 0,
            }
            if gate(game, features, trace):
                gated_count += 1
                policy_scores.append(second_score)
            else:
                policy_scores.append(single_score)
                if first_cost is not None:
                    retained_late_successes += 1
                else:
                    retained_failures += 1
        deltas[game] = (
            statistics.mean(policy_scores)
            - statistics.mean(single_scores)
        )
    return {
        "delta": statistics.mean(deltas.values()),
        "bootstrap_lower": _bootstrap_lower(deltas),
        "wins": sum(value > 0 for value in deltas.values()),
        "losses": sum(value < 0 for value in deltas.values()),
        "ties": sum(value == 0 for value in deltas.values()),
        "trigger_count": trigger_count,
        "gated_count": gated_count,
        "retained_late_successes": retained_late_successes,
        "retained_failures": retained_failures,
        "per_game_delta": deltas,
    }


def _evaluate_trace_gate(
    grouped: dict[str, list[dict[str, Any]]],
    traces: dict[str, dict[str, Any]],
    gate: Callable[[dict[str, Any]], bool],
) -> dict[str, Any]:
    deltas: dict[str, float] = {}
    trigger_count = 0
    gated_count = 0
    retained_late_successes = 0
    retained_failures = 0
    for game, runs in grouped.items():
        human_actions = (
            float(runs[0]["base_actions_per_level"][0])
            if runs and runs[0].get("base_actions_per_level")
            else 25.0
        )
        second_scores, _ = _second_attempt_scores(runs, human_actions)
        second_score = statistics.mean(second_scores)
        trace = traces[game]
        single_scores = []
        policy_scores = []
        for run in runs:
            actions = run.get("actions_per_level") or []
            completed = (
                int(run.get("levels_completed") or 0) >= 1 and actions
            )
            first_cost = float(actions[0]) if completed else None
            level_actions = float(actions[0]) if actions else 0.0
            single_score = (
                _level_score(human_actions, first_cost)
                if first_cost is not None
                else 0.0
            )
            single_scores.append(single_score)
            if first_cost is not None and first_cost <= THRESHOLD:
                policy_scores.append(single_score)
            elif level_actions < THRESHOLD:
                policy_scores.append(single_score)
            else:
                trigger_count += 1
                if (
                    trace.get("observed_at_threshold")
                    and gate(trace)
                ):
                    gated_count += 1
                    policy_scores.append(second_score)
                else:
                    policy_scores.append(single_score)
                    if first_cost is not None:
                        retained_late_successes += 1
                    else:
                        retained_failures += 1
        deltas[game] = (
            statistics.mean(policy_scores)
            - statistics.mean(single_scores)
        )
    return {
        "delta": statistics.mean(deltas.values()),
        "bootstrap_lower": _bootstrap_lower(deltas),
        "wins": sum(value > 0 for value in deltas.values()),
        "losses": sum(value < 0 for value in deltas.values()),
        "ties": sum(value == 0 for value in deltas.values()),
        "trigger_count": trigger_count,
        "gated_count": gated_count,
        "retained_late_successes": retained_late_successes,
        "retained_failures": retained_failures,
        "per_game_delta": deltas,
    }


def _clean_metrics(metrics: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in metrics.items()
        if key != "per_game_delta"
    }


def build_report(
    benchmark_path: Path = DEFAULT_BENCHMARK,
    events_dir: Path = DEFAULT_EVENTS,
) -> dict[str, Any]:
    payload = json.loads(benchmark_path.read_text(encoding="utf-8"))
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in payload.get("game_runs", []):
        grouped[str(run["game_id"])].append(run)
    traces = {
        game: trace_features(events_dir / f"{game}_p0_events.jsonl")
        for game in grouped
    }

    action_conditions: dict[str, Callable[..., bool]] = {}
    for value in (0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        action_conditions[f"repeat20>={value}"] = (
            lambda _game, features, _trace, value=value: (
                features["repeat20"] >= value
            )
        )
    for value in (0.4, 0.5, 0.6, 0.7, 0.8):
        action_conditions[f"repeat40>={value}"] = (
            lambda _game, features, _trace, value=value: (
                features["repeat40"] >= value
            )
        )
    for value in (0.1, 0.15, 0.2, 0.25, 0.3, 0.4):
        action_conditions[f"unique20<={value}"] = (
            lambda _game, features, _trace, value=value: (
                features["unique20"] <= value
            )
        )
    for value in (5, 8, 10, 12):
        action_conditions[f"longest20>={value}"] = (
            lambda _game, features, _trace, value=value: (
                features["longest20"] >= value
            )
        )
    for value in (0.8, 0.85, 0.9):
        action_conditions[f"zero_token20>={value}"] = (
            lambda _game, features, _trace, value=value: (
                features["zero_token20"] >= value
            )
        )

    trace_conditions: dict[str, Callable[[dict[str, Any]], bool]] = {}
    for value in (0.3, 0.4, 0.5, 0.6):
        trace_conditions[f"noop_hud20>={value}"] = (
            lambda trace, value=value: trace["noop_hud20"] >= value
        )
    for value in (0.3, 0.4, 0.5):
        trace_conditions[f"noop_hud40>={value}"] = (
            lambda trace, value=value: trace["noop_hud40"] >= value
        )
    for value in (0.2, 0.4, 0.5):
        trace_conditions[f"effective_change20<={value}"] = (
            lambda trace, value=value: (
                trace["effective_change20"] <= value
            )
        )

    unconditional = _evaluate_gate(
        grouped,
        lambda _game, _features, _trace: True,
    )
    action_results = {
        name: _clean_metrics(_evaluate_gate(grouped, gate))
        for name, gate in action_conditions.items()
    }
    trace_results = {
        name: _clean_metrics(
            _evaluate_trace_gate(grouped, traces, gate)
        )
        for name, gate in trace_conditions.items()
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "benchmark": str(benchmark_path),
            "events": str(events_dir),
            "games": len(grouped),
            "runs": len(payload.get("game_runs", [])),
            "threshold": THRESHOLD,
        },
        "claim_boundary": (
            "Conditional retry evidence is exploratory. Action history is "
            "available for all runs, while visible no-op/HUD effects are "
            "available only for pass-0 runs that reach action 140 on level 1. "
            "A same-context RESET is not the independent second pass used in "
            "the score proxy. This pass-0-only audit is superseded by exact "
            "first-level replay in "
            "research/ARC3_EXACT_CONDITIONAL_RETRY_AUDIT_20261025.md."
        ),
        "unconditional_140": _clean_metrics(unconditional),
        "action_history_gate_sweep": action_results,
        "trace_condition_game_gate_sweep": trace_results,
        "trace_observations": traces,
        "decision": {
            "selected_policy": "unconditional_retry_at_140",
            "conditional_gate_enabled": False,
            "superseded_by": (
                "research/ARC3_EXACT_CONDITIONAL_RETRY_AUDIT_20261025.md"
            ),
            "reason": (
                "Historical pass-0-only audit. No action-history gate improved "
                "the reachable score proxy. "
                "Visible-effect gates cover only five pass-0 games that reach "
                "the checkpoint, too little support to replace the stronger "
                "multi-pass unconditional proxy. Retain unconditional 140 as "
                "the controlled P0. The exact-replay follow-up subsequently "
                "evaluated checkpoint effects for all 500 runs and reached the "
                "same no-gate decision."
            ),
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    base = report["unconditional_140"]
    action_rows = sorted(
        report["action_history_gate_sweep"].items(),
        key=lambda item: item[1]["delta"],
        reverse=True,
    )
    trace_rows = sorted(
        report["trace_condition_game_gate_sweep"].items(),
        key=lambda item: item[1]["delta"],
        reverse=True,
    )
    observed = [
        (game, row)
        for game, row in report["trace_observations"].items()
        if row.get("observed_at_threshold")
    ]
    lines = [
        "# ARC-AGI-3 Conditional Level-1 Retry Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "## Unconditional 140-action reference",
        "",
        f"- Reachable score delta: `{base['delta']:+.3f}`",
        f"- Game-bootstrap lower bound: `{base['bootstrap_lower']:+.3f}`",
        f"- W/L/T: `{base['wins']}/{base['losses']}/{base['ties']}`",
        f"- Triggerable runs: `{base['trigger_count']}`; retried: "
        f"`{base['gated_count']}`",
        "",
        "## Action-history gates",
        "",
        "| Gate | Delta | Lower | W/L/T | Gated/triggers | "
        "Late successes retained | Failures retained |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, row in action_rows:
        lines.append(
            f"| `{name}` | {row['delta']:+.3f} | "
            f"{row['bootstrap_lower']:+.3f} | "
            f"{row['wins']}/{row['losses']}/{row['ties']} | "
            f"{row['gated_count']}/{row['trigger_count']} | "
            f"{row['retained_late_successes']} | "
            f"{row['retained_failures']} |"
        )
    lines.extend(
        [
            "",
            "## Visible-effect gates",
            "",
            "These gates use pass-0 boards only. Their game-level results are "
            "reported for diagnosis, not promotion, because most games do not "
            "have a visible checkpoint at action 140.",
            "",
            f"Observable pass-0 checkpoint games: `{len(observed)}/{len(report['trace_observations'])}`.",
            "",
            "| Gate | Delta | Lower | W/L/T | Extrapolated gated/triggers |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for name, row in trace_rows:
        lines.append(
            f"| `{name}` | {row['delta']:+.3f} | "
            f"{row['bootstrap_lower']:+.3f} | "
            f"{row['wins']}/{row['losses']}/{row['ties']} | "
            f"{row['gated_count']}/{row['trigger_count']} |"
        )
    lines.extend(
        [
            "",
            "## Observable checkpoint features",
            "",
            "| Game | No-op/HUD 20 | No-op/HUD 40 | Effective 20 | "
            "Cycle depth |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for game, row in observed:
        lines.append(
            f"| `{game.split('-')[0]}` | "
            f"{row['noop_hud20']:.2f} | "
            f"{row['noop_hud40']:.2f} | "
            f"{row['effective_change20']:.2f} | "
            f"{row['cycle_depth']} |"
        )
    lines.extend(
        [
            "",
            "## Decision",
            "",
            report["decision"]["reason"],
            "",
            "No conditional gate is added to the current candidate. The next "
            "trace collection should record, for every run that reaches the "
            "threshold: recent no-op/HUD ratio, recent effective-change ratio, "
            "cycle depth, next-level transition, and post-RESET outcome.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    report = build_report()
    DEFAULT_JSON.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    DEFAULT_MARKDOWN.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["unconditional_140"], indent=2))
    print(json.dumps(report["decision"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
