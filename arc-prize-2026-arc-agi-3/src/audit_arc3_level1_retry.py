"""Audit the expected value of one level-1 reset/retry."""

from __future__ import annotations

import json
import random
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK = (
    ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
)
DEFAULT_JSON = ROOT / "research" / "ARC3_LEVEL1_RETRY_AUDIT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_LEVEL1_RETRY_AUDIT.md"
THRESHOLDS = (50, 75, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200)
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


def _nested_threshold_selection(
    thresholds: dict[str, dict[str, Any]],
    *,
    delta_field: str,
) -> dict[str, Any]:
    """Select a threshold without using the held-out game's score delta."""

    threshold_keys = sorted(thresholds, key=int)
    all_games = sorted(thresholds[threshold_keys[0]]["per_game"])
    selected_thresholds: dict[str, int] = {}
    heldout_deltas: dict[str, float] = {}
    for heldout in all_games:
        train_games = [game for game in all_games if game != heldout]
        zero_loss = [
            threshold
            for threshold in threshold_keys
            if all(
                thresholds[threshold]["per_game"][game][delta_field] >= 0
                for game in train_games
            )
        ]
        candidates = zero_loss or threshold_keys
        selected = max(
            candidates,
            key=lambda threshold: (
                statistics.mean(
                    thresholds[threshold]["per_game"][game][delta_field]
                    for game in train_games
                ),
                -int(threshold),
            ),
        )
        selected_thresholds[heldout] = int(selected)
        heldout_deltas[heldout] = thresholds[selected]["per_game"][
            heldout
        ][delta_field]
    return {
        "selected_threshold_counts": {
            str(threshold): sum(
                value == threshold
                for value in selected_thresholds.values()
            )
            for threshold in set(selected_thresholds.values())
        },
        "heldout_mean_score_delta": statistics.mean(
            heldout_deltas.values()
        ),
        "heldout_wins": sum(value > 0 for value in heldout_deltas.values()),
        "heldout_losses": sum(
            value < 0 for value in heldout_deltas.values()
        ),
        "heldout_ties": sum(value == 0 for value in heldout_deltas.values()),
        "selected_thresholds": selected_thresholds,
        "heldout_score_deltas": heldout_deltas,
    }


def build_report(
    benchmark_path: Path = DEFAULT_BENCHMARK,
) -> dict[str, Any]:
    payload = json.loads(benchmark_path.read_text(encoding="utf-8"))
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in payload.get("game_runs", []):
        grouped[str(run["game_id"])].append(run)
    thresholds = {}
    for threshold in THRESHOLDS:
        per_game = {}
        single_scores = []
        reset_scores = []
        score_deltas = []
        score_delta_by_game = {}
        reachable_single_scores = []
        reachable_scores = []
        reachable_score_deltas = []
        reachable_score_delta_by_game = {}
        reachable_coverage_deltas: dict[str, float] = {}
        reachable_resets = 0
        unreachable_failures = 0
        for game, runs in grouped.items():
            successes = 0
            late_successes = 0
            attempts = 0
            for run in runs:
                actions = run.get("actions_per_level") or []
                if not actions:
                    continue
                attempts += 1
                completed_l1 = int(run.get("levels_completed") or 0) >= 1
                first_cost = int(actions[0])
                if completed_l1 and first_cost <= threshold:
                    successes += 1
                elif completed_l1:
                    late_successes += 1
            probability = successes / attempts if attempts else 0.0
            human_actions = (
                float(runs[0]["base_actions_per_level"][0])
                if runs and runs[0].get("base_actions_per_level")
                else 25.0
            )

            game_single_scores = []
            for run in runs:
                actions = run.get("actions_per_level") or []
                completed = int(run.get("levels_completed") or 0) >= 1
                game_single_scores.append(
                    _level_score(human_actions, float(actions[0]))
                    if completed and actions
                    else 0.0
                )
            game_reset_scores = []
            for first in runs:
                for second in runs:
                    first_actions = first.get("actions_per_level") or []
                    second_actions = second.get("actions_per_level") or []
                    first_completed = (
                        int(first.get("levels_completed") or 0) >= 1
                        and first_actions
                    )
                    second_completed = (
                        int(second.get("levels_completed") or 0) >= 1
                        and second_actions
                    )
                    first_cost = (
                        float(first_actions[0])
                        if first_completed
                        else None
                    )
                    second_cost = (
                        float(second_actions[0])
                        if second_completed
                        else None
                    )
                    if first_cost is not None and first_cost <= threshold:
                        score = _level_score(human_actions, first_cost)
                    elif (
                        second_cost is not None
                        and second_cost <= threshold
                    ):
                        score = _level_score(
                            human_actions,
                            threshold + 1.0 + second_cost
                        )
                    else:
                        score = 0.0
                    game_reset_scores.append(score)
            single_score = statistics.mean(game_single_scores)
            reset_score = statistics.mean(game_reset_scores)
            single_scores.append(single_score)
            reset_scores.append(reset_score)
            score_deltas.append(reset_score - single_score)
            score_delta_by_game[game] = reset_score - single_score

            # A retry can only be paid after the first run has reached the
            # threshold. The legacy proxy above treats every failed run as if
            # a reset were available even when the run ended before the
            # checkpoint. This reachable proxy preserves those baseline
            # outcomes and only substitutes a second attempt for runs that
            # actually cross the threshold.
            second_scores = []
            second_successes = 0
            for second in runs:
                second_actions = second.get("actions_per_level") or []
                second_completed = (
                    int(second.get("levels_completed") or 0) >= 1
                    and second_actions
                )
                second_cost = (
                    float(second_actions[0])
                    if second_completed
                    else None
                )
                if (
                    second_cost is not None
                    and second_cost <= threshold
                ):
                    second_scores.append(
                        _level_score(
                            human_actions,
                            threshold + 1.0 + second_cost,
                        )
                    )
                    second_successes += 1
                else:
                    second_scores.append(0.0)
            second_score = statistics.mean(second_scores)
            second_success_probability = (
                second_successes / attempts if attempts else 0.0
            )
            game_reachable_scores = []
            game_reachable_successes = 0.0
            for first in runs:
                first_actions = first.get("actions_per_level") or []
                first_completed = (
                    int(first.get("levels_completed") or 0) >= 1
                    and first_actions
                )
                first_cost = (
                    float(first_actions[0])
                    if first_completed
                    else None
                )
                first_score = (
                    _level_score(human_actions, first_cost)
                    if first_cost is not None
                    else 0.0
                )
                if first_cost is not None and first_cost <= threshold:
                    game_reachable_scores.append(first_score)
                    game_reachable_successes += 1.0
                    continue
                first_level_actions = (
                    float(first_actions[0])
                    if first_actions
                    else 0.0
                )
                if first_level_actions < threshold:
                    game_reachable_scores.append(first_score)
                    unreachable_failures += 1
                    continue
                reachable_resets += 1
                game_reachable_scores.append(second_score)
                game_reachable_successes += second_success_probability

            reachable_single_score = statistics.mean(game_single_scores)
            reachable_score = statistics.mean(game_reachable_scores)
            reachable_delta = reachable_score - reachable_single_score
            reachable_single_scores.append(reachable_single_score)
            reachable_scores.append(reachable_score)
            reachable_score_deltas.append(reachable_delta)
            reachable_score_delta_by_game[game] = reachable_delta
            reachable_coverage_deltas[game] = (
                game_reachable_successes / attempts
                - probability
                if attempts
                else 0.0
            )
            per_game[game] = {
                "attempts": attempts,
                "passes_with_l1_within_budget": successes,
                "passes_with_l1_after_budget": late_successes,
                "single_attempt_probability": probability,
                "two_attempt_probability": 1.0 - (1.0 - probability) ** 2,
                "expected_coverage_gain": probability,
                "level_score_proxy_delta": (
                    reset_score - single_score
                ),
                "reachable_level_score_proxy_delta": reachable_delta,
            }
        single = sum(
            row["single_attempt_probability"]
            for row in per_game.values()
        )
        double = sum(
            row["two_attempt_probability"]
            for row in per_game.values()
        )
        deltas = {
            game: row["two_attempt_probability"]
            - row["single_attempt_probability"]
            for game, row in per_game.items()
        }
        thresholds[str(threshold)] = {
            "games": len(per_game),
            "single_attempt_expected_coverage": single,
            "two_attempt_expected_coverage": double,
            "coverage_gain": double - single,
            "relative_gain": (
                (double - single) / single if single else 0.0
            ),
            "game_bootstrap_lower_gain": _bootstrap_lower(deltas),
            "games_with_expected_gain": sum(
                row["two_attempt_probability"]
                > row["single_attempt_probability"]
                for row in per_game.values()
            ),
            "total_late_successes_at_risk": sum(
                row["passes_with_l1_after_budget"]
                for row in per_game.values()
            ),
            "single_level_score_proxy": statistics.mean(single_scores),
            "reset_level_score_proxy": statistics.mean(reset_scores),
            "level_score_proxy_gain": statistics.mean(score_deltas),
            "level_score_proxy_game_bootstrap_lower": _bootstrap_lower(
                score_delta_by_game
            ),
            "score_proxy_game_wins": sum(delta > 0 for delta in score_deltas),
            "score_proxy_game_losses": sum(delta < 0 for delta in score_deltas),
            "score_proxy_game_ties": sum(delta == 0 for delta in score_deltas),
            "reachable_single_attempt_expected_coverage": sum(
                row["single_attempt_probability"]
                for row in per_game.values()
            ),
            "reachable_two_attempt_expected_coverage": sum(
                row["single_attempt_probability"] + delta
                for game, row in per_game.items()
                for delta in (
                    reachable_coverage_deltas[game],
                )
            ),
            "reachable_coverage_gain": sum(
                reachable_coverage_deltas.values()
            ),
            "reachable_coverage_game_bootstrap_lower": _bootstrap_lower(
                reachable_coverage_deltas
            ),
            "reachable_single_level_score_proxy": statistics.mean(
                reachable_single_scores
            ),
            "reachable_level_score_proxy": statistics.mean(
                reachable_scores
            ),
            "reachable_level_score_proxy_gain": statistics.mean(
                reachable_score_deltas
            ),
            "reachable_level_score_proxy_game_bootstrap_lower": (
                _bootstrap_lower(reachable_score_delta_by_game)
            ),
            "reachable_score_proxy_game_wins": sum(
                delta > 0 for delta in reachable_score_deltas
            ),
            "reachable_score_proxy_game_losses": sum(
                delta < 0 for delta in reachable_score_deltas
            ),
            "reachable_score_proxy_game_ties": sum(
                delta == 0 for delta in reachable_score_deltas
            ),
            "reachable_reset_attempts": reachable_resets,
            "unreachable_failure_attempts": unreachable_failures,
            "per_game": per_game,
        }
    nested_selection = _nested_threshold_selection(
        thresholds,
        delta_field="level_score_proxy_delta",
    )
    reachable_nested_selection = _nested_threshold_selection(
        thresholds,
        delta_field="reachable_level_score_proxy_delta",
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "path": str(benchmark_path),
            "n_passes": payload.get("n_passes"),
            "runs": len(payload.get("game_runs", [])),
        },
        "claim_boundary": (
            "Independent-pass proxy from the Tufa 25x20 corpus. A reset on the "
            "same model/context is not an independent attempt, so this is not "
            "a hidden-score estimate."
        ),
        "thresholds": thresholds,
        "nested_threshold_selection": nested_selection,
        "reachable_nested_threshold_selection": (
            reachable_nested_selection
        ),
        "reachability_note": (
            "The legacy proxy assumes a second independent attempt is "
            "available for every failed run. The reachable proxy only spends "
            "RESET when the first run actually reaches the threshold before "
            "ending. In both proxies, the second-attempt score is the mean "
            "over independent passes, not an oracle best-of-pass outcome."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC-AGI-3 Level-1 Reset/Retry Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "| First-attempt budget | Single coverage | Two attempts | Gain | "
        "Score proxy | W/L/T | Coverage lower | Score lower | "
        "Late-success risk |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for threshold, row in report["thresholds"].items():
        lines.append(
            f"| {threshold} | "
            f"{row['single_attempt_expected_coverage']:.2f} | "
            f"{row['two_attempt_expected_coverage']:.2f} | "
            f"{row['coverage_gain']:+.2f} | "
            f"{row['reset_level_score_proxy']:.3f} "
            f"({row['level_score_proxy_gain']:+.3f}) | "
            f"{row['score_proxy_game_wins']}/"
            f"{row['score_proxy_game_losses']}/"
            f"{row['score_proxy_game_ties']} | "
            f"{row['game_bootstrap_lower_gain']:+.2f} | "
            f"{row['level_score_proxy_game_bootstrap_lower']:+.3f} | "
            f"{row['total_late_successes_at_risk']} |"
        )
    lines.extend(
        [
            "",
            "## Reachability-corrected proxy",
            "",
            "The table above is retained for backward comparability, but it "
            "assumes every failed run could reach the retry threshold. The "
            "following table only permits RESET when the first run actually "
            "crosses that threshold. It still uses independent passes as the "
            "second-attempt distribution and therefore remains an offline "
            "proxy, not a hidden-score estimate.",
            "",
            "| Retry budget | Reachable score proxy | Delta | W/L/T | "
            "Coverage gain | Score lower | Reachable resets | "
            "Late-success risk |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for threshold, row in report["thresholds"].items():
        lines.append(
            f"| {threshold} | "
            f"{row['reachable_level_score_proxy']:.3f} | "
            f"{row['reachable_level_score_proxy_gain']:+.3f} | "
            f"{row['reachable_score_proxy_game_wins']}/"
            f"{row['reachable_score_proxy_game_losses']}/"
            f"{row['reachable_score_proxy_game_ties']} | "
            f"{row['reachable_coverage_gain']:+.3f} | "
            f"{row['reachable_level_score_proxy_game_bootstrap_lower']:+.3f} | "
            f"{row['reachable_reset_attempts']} | "
            f"{row['total_late_successes_at_risk']} |"
        )
    reachable_nested = report["reachable_nested_threshold_selection"]
    lines.extend(
        [
            "",
            "## Leave-one-game-out threshold selection",
            "",
            "Legacy full-attempt proxy:",
            "",
            f"- Selected thresholds: "
            f"`{report['nested_threshold_selection']['selected_threshold_counts']}`",
            f"- Held-out mean score delta: "
            f"`{report['nested_threshold_selection']['heldout_mean_score_delta']:+.3f}`",
            f"- Held-out W/L/T: "
            f"`{report['nested_threshold_selection']['heldout_wins']}/"
            f"{report['nested_threshold_selection']['heldout_losses']}/"
            f"{report['nested_threshold_selection']['heldout_ties']}`",
            "",
            "Reachability-corrected proxy:",
            "",
            f"- Selected thresholds: "
            f"`{reachable_nested['selected_threshold_counts']}`",
            f"- Held-out mean score delta: "
            f"`{reachable_nested['heldout_mean_score_delta']:+.3f}`",
            f"- Held-out W/L/T: "
            f"`{reachable_nested['heldout_wins']}/"
            f"{reachable_nested['heldout_losses']}/"
            f"{reachable_nested['heldout_ties']}`",
            "",
            "## Decision",
            "",
            "Retain 140 actions as the current P0 threshold, but do not call it "
            "a zero-regression choice. Under the reachability-corrected proxy "
            "it keeps a positive game-cluster lower bound at a much lower "
            "estimated gain than the legacy table. A 170-action threshold is "
            "the lower-risk alternative because it has no game-level score "
            "regressions and fewer late-success exposures, at the cost of "
            "roughly half the reachable score proxy. Only a matched dev run "
            "can choose between 140 and 170. The reset must remain one-shot "
            "and separately switchable.",
            "",
            "Conditional-gate follow-up: "
            "`research/ARC3_EXACT_CONDITIONAL_RETRY_AUDIT_20261025.md`.",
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
    print(json.dumps(report["thresholds"], indent=2)[:12000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
