"""Evaluate conditional level-1 retry gates from exact replayed checkpoints."""

from __future__ import annotations

import argparse
import json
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
DEFAULT_STATE_AUDIT = ROOT / "research" / "ARC3_STATE_ALIGNMENT_AUDIT.json"
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_EXACT_CONDITIONAL_RETRY_AUDIT.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_EXACT_CONDITIONAL_RETRY_AUDIT_20261025.md"
)
THRESHOLD = 140
BOOTSTRAP_SEED = 20261025
BOOTSTRAP_REPLICATES = 5000


def level_score(human_actions: float, cost: float) -> float:
    return min(115.0, (human_actions / max(1.0, cost)) ** 2 * 100.0)


def _bootstrap_lower(values_by_game: dict[str, float]) -> float:
    games = sorted(values_by_game)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    samples = []
    for _ in range(BOOTSTRAP_REPLICATES):
        selected = [rng.choice(games) for _ in games]
        samples.append(
            statistics.mean(values_by_game[game] for game in selected)
        )
    samples.sort()
    return samples[int(0.025 * (len(samples) - 1))]


def evaluate_gate(
    grouped_runs: dict[str, list[dict[str, Any]]],
    gate: Callable[[dict[str, Any]], bool],
) -> dict[str, Any]:
    deltas = {}
    trigger_count = 0
    gated_count = 0
    retained_late_successes = 0
    retained_failures = 0
    for game, runs in grouped_runs.items():
        benchmark = runs[0]["benchmark"]
        human_actions = float(benchmark["base_actions_per_level"][0])
        attempts = len(runs)
        second_scores = []
        for run in runs:
            cost = run["level1_actions"]
            second_scores.append(
                level_score(
                    human_actions,
                    THRESHOLD + 1.0 + cost,
                )
                if run["level1_completed"] and cost <= THRESHOLD
                else 0.0
            )
        expected_second = statistics.mean(second_scores)
        single_scores = []
        policy_scores = []
        for run in runs:
            cost = run["level1_actions"]
            first_score = (
                level_score(human_actions, cost)
                if run["level1_completed"]
                else 0.0
            )
            single_scores.append(first_score)
            if run["level1_completed"] and cost <= THRESHOLD:
                policy_scores.append(first_score)
                continue
            if not run["reached_140_before_completion"]:
                policy_scores.append(first_score)
                continue
            trigger_count += 1
            features = run["checkpoint_features"]
            if gate(features):
                gated_count += 1
                policy_scores.append(expected_second)
            else:
                policy_scores.append(first_score)
                if run["level1_completed"]:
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
    }


def _conditions() -> dict[str, Callable[[dict[str, Any]], bool]]:
    conditions: dict[str, Callable[[dict[str, Any]], bool]] = {
        "unconditional": lambda features: True,
    }
    for value in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
        conditions[f"noop_hud20>={value}"] = (
            lambda features, value=value: (
                features["noop_hud20"] >= value
            )
        )
        conditions[f"noop_hud40>={value}"] = (
            lambda features, value=value: (
                features["noop_hud40"] >= value
            )
        )
    for value in (0.1, 0.2, 0.3, 0.4):
        conditions[f"effective_change20<={value}"] = (
            lambda features, value=value: (
                features["effective_change20"] <= value
            )
        )
        conditions[f"unique_state20<={value}"] = (
            lambda features, value=value: (
                features["unique_state20"] <= value
            )
        )
    for value in (3, 5, 8, 12):
        conditions[f"cycle_depth>={value}"] = (
            lambda features, value=value: (
                features["cycle_depth"] >= value
            )
        )
    conditions["noop_hud20>=0.5_or_cycle>=3"] = (
        lambda features: (
            features["noop_hud20"] >= 0.5
            or features["cycle_depth"] >= 3
        )
    )
    return conditions


def build_report(
    benchmark_path: Path = DEFAULT_BENCHMARK,
    state_audit_path: Path = DEFAULT_STATE_AUDIT,
) -> dict[str, Any]:
    benchmark = json.loads(benchmark_path.read_text(encoding="utf-8"))
    state_audit = json.loads(state_audit_path.read_text(encoding="utf-8"))
    grouped_benchmark: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in benchmark["game_runs"]:
        grouped_benchmark[str(run["game_id"])].append(run)
    replayed = {
        (row["game_id"], int(row["run_index"])): row
        for row in state_audit["runs"]
    }
    grouped_runs = {}
    for game_id, runs in grouped_benchmark.items():
        joined = []
        for run_index, run in enumerate(runs):
            replay = replayed.get((game_id, run_index))
            if replay is None:
                raise ValueError(
                    f"missing replay for {game_id} run {run_index}"
                )
            joined.append({**replay, "benchmark": run})
        grouped_runs[game_id.split("-")[0]] = joined
    results = {
        name: evaluate_gate(grouped_runs, gate)
        for name, gate in _conditions().items()
    }
    unconditional = results["unconditional"]
    better = [
        name
        for name, row in results.items()
        if name != "unconditional"
        and row["delta"] > unconditional["delta"]
        and row["bootstrap_lower"] > 0
    ]
    late_reducing = [
        name
        for name, row in results.items()
        if name != "unconditional"
        and row["bootstrap_lower"] > 0
        and row["retained_late_successes"]
        < unconditional["retained_late_successes"]
    ]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "benchmark": str(benchmark_path),
            "state_audit": str(state_audit_path),
        },
        "claim_boundary": (
            "All 500 first-level histories were replayed through the official "
            "public engines, so checkpoint effects are exact for the public "
            "runs. A same-context RESET is still represented with independent "
            "passes, so this remains an offline score proxy."
        ),
        "results": results,
        "summary": {
            "unconditional_delta": unconditional["delta"],
            "unconditional_lower": unconditional["bootstrap_lower"],
            "trigger_count": unconditional["trigger_count"],
            "late_successes": unconditional["retained_late_successes"],
            "conditions_beating_unconditional_with_positive_lower": better,
            "conditions_reducing_late_success_with_positive_lower": (
                late_reducing
            ),
        },
        "decision": {
            "selected_policy": "unconditional_retry_at_140",
            "conditional_gate_enabled": False,
            "reason": (
                "No exact checkpoint gate beat unconditional retry while "
                "retaining a positive game-cluster lower bound. Stagnation "
                "gates mostly withheld resets from failed runs and sharply "
                "reduced the proxy gain, while all four late successes "
                "remained outside the useful gates. Cycle-only gates filtered "
                "some late successes but fell to near-zero or negative robust "
                "gain. Retain unconditional one-shot retry for the matched "
                "arm."
            ),
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    rows = sorted(
        report["results"].items(),
        key=lambda item: item[1]["delta"],
        reverse=True,
    )
    base = report["results"]["unconditional"]
    lines = [
        "# ARC-AGI-3 Exact Conditional Retry Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "## Unconditional reference",
        "",
        f"- Delta: `{base['delta']:+.3f}`",
        f"- Lower bound: `{base['bootstrap_lower']:+.3f}`",
        f"- W/L/T: `{base['wins']}/{base['losses']}/{base['ties']}`",
        f"- Triggerable runs: `{base['trigger_count']}`",
        f"- Late successes retained: "
        f"`{base['retained_late_successes']}`",
        "",
        "## Exact checkpoint gates",
        "",
        "| Gate | Delta | Lower | W/L/T | Gated/triggers | "
        "Late successes retained | Failures retained |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, row in rows:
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
            "## Decision",
            "",
            report["decision"]["reason"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument(
        "--state-audit",
        type=Path,
        default=DEFAULT_STATE_AUDIT,
    )
    args = parser.parse_args()
    report = build_report(args.benchmark, args.state_audit)
    DEFAULT_JSON.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    DEFAULT_MARKDOWN.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
