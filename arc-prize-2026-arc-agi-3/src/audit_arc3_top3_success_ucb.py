"""Audit a conservative success-rate UCB for the ARC3 top3 action prior."""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np

from src.audit_arc3_failure_memory import load_transitions
from src.audit_arc3_top3_temporal_stability import (
    CONTROL_UNIVERSE,
    DATASETS,
    SUCCESS_EFFECTS,
    canonical_action,
    is_control,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "research" / "ARC3_TOP3_SUCCESS_UCB_AUDIT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_TOP3_SUCCESS_UCB_AUDIT.md"
TAILS = (None, 30, 15)
GATE_MASS = 0.8
MIN_ACTIONS = 30
EXPLORATION_Z = 0.5
JEFFREYS_ALPHA = 0.5
JEFFREYS_BETA = 0.5
BOOTSTRAP_SEED = 20261025
BOOTSTRAP_REPLICATES = 5000


def action_statistics(
    history: Iterable[tuple[str, str]],
) -> tuple[Counter[str], Counter[str], int]:
    counts: Counter[str] = Counter()
    successes: Counter[str] = Counter()
    for raw_action, raw_effect in history:
        action = canonical_action(raw_action)
        if action not in CONTROL_UNIVERSE:
            continue
        counts[action] += 1
        successes[action] += int(str(raw_effect) in SUCCESS_EFFECTS)
    return counts, successes, sum(counts.values())


def rank_actions(
    history: Iterable[tuple[str, str]],
    *,
    mode: str = "bayesian_ucb",
    limit: int = 3,
    exploration_z: float = EXPLORATION_Z,
) -> list[str]:
    """Rank all canonical controls without requiring prior exploration."""

    counts, successes, _total = action_statistics(history)
    legal = list(CONTROL_UNIVERSE)
    if mode == "frequency":
        return sorted(
            legal,
            key=lambda action: (-counts[action], legal.index(action)),
        )[:limit]
    if mode not in {"bayesian_ucb", "bayesian_ucb_dominance"}:
        raise ValueError(f"unknown ranking mode: {mode}")

    def score(action: str) -> float:
        calls = counts[action]
        alpha = successes[action] + JEFFREYS_ALPHA
        beta = calls - successes[action] + JEFFREYS_BETA
        total = alpha + beta
        mean = alpha / total
        variance = alpha * beta / (total * total * (total + 1.0))
        return mean + exploration_z * math.sqrt(variance)

    ucb_ranked = sorted(
        legal,
        key=lambda action: (
            -score(action),
            -counts[action],
            legal.index(action),
        ),
    )
    ucb_selected = ucb_ranked[:limit]
    if mode == "bayesian_ucb":
        return ucb_selected
    frequency_selected = rank_actions(
        history,
        mode="frequency",
        limit=limit,
    )
    added = [
        action for action in ucb_selected if action not in frequency_selected
    ]
    removed = [
        action
        for action in frequency_selected
        if action not in ucb_selected
    ]

    def posterior_mean(action: str) -> float:
        alpha = successes[action] + JEFFREYS_ALPHA
        beta = counts[action] - successes[action] + JEFFREYS_BETA
        return alpha / (alpha + beta)

    if (
        not added
        or not removed
        or min(posterior_mean(action) for action in added)
        >= max(posterior_mean(action) for action in removed)
    ):
        return ucb_selected
    return frequency_selected


def gate_passes(
    history: Iterable[tuple[str, str]],
    *,
    minimum_actions: int = MIN_ACTIONS,
    minimum_top3_mass: float = GATE_MASS,
) -> bool:
    """Preserve the existing frequency-mass eligibility gate unchanged."""

    materialized = list(history)
    counts, _successes, total = action_statistics(materialized)
    if total < minimum_actions:
        return False
    if minimum_top3_mass <= 0:
        return True
    frequent = rank_actions(materialized, mode="frequency")
    posterior_mass = (
        sum(counts[action] for action in frequent)
        + JEFFREYS_ALPHA * len(frequent)
    ) / (total + JEFFREYS_ALPHA * len(CONTROL_UNIVERSE))
    return posterior_mass >= minimum_top3_mass


def _trim_level_history(
    levels: Sequence[Sequence[tuple[str, str]]],
    tail: int | None,
) -> list[tuple[str, str]]:
    if tail is None:
        return [pair for level in levels for pair in level]
    return [
        pair
        for level in levels
        for pair in list(level)[-int(tail) :]
    ]


def _bootstrap_lower(values_by_game: dict[str, float]) -> float:
    games = sorted(values_by_game)
    if not games:
        return 0.0
    values = np.asarray([values_by_game[game] for game in games])
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    samples = np.empty(BOOTSTRAP_REPLICATES, dtype=float)
    for index in range(BOOTSTRAP_REPLICATES):
        samples[index] = values[
            rng.integers(0, len(values), len(values))
        ].mean()
    return float(np.quantile(samples, 0.025))


def evaluate_dataset(
    path: Path,
    *,
    tails: Sequence[int | None] = TAILS,
) -> dict[str, Any]:
    rows = load_transitions(path)
    by_run: dict[str, list[dict[str, Any]]] = defaultdict(list)
    game_by_run: dict[str, str] = {}
    for row in rows:
        by_run[str(row["path"])].append(row)
        game_by_run[str(row["path"])] = str(row["game"])

    output: dict[str, Any] = {}
    for tail in tails:
        hits_by_game: dict[str, int] = defaultdict(int)
        baseline_by_game: dict[str, int] = defaultdict(int)
        injections_by_game: dict[str, int] = defaultdict(int)
        aggregate = {
            "ungated_injections": 0,
            "gated_injections": 0,
            "control_first": 0,
            "frequency_top3_hits": 0,
            "ucb_top3_hits": 0,
            "frequency_effective_hits": 0,
            "ucb_effective_hits": 0,
            "set_changed_injections": 0,
            "set_change_hits_gained": 0,
            "set_change_hits_lost": 0,
            "dominance_top3_hits": 0,
            "dominance_effective_hits": 0,
            "dominance_set_changed_injections": 0,
            "dominance_frequency_fallbacks": 0,
        }
        changed_examples = []
        for run_path, run_rows in by_run.items():
            game = game_by_run[run_path]
            current_level: int | None = None
            current_actions: list[tuple[str, str]] = []
            completed_levels: list[list[tuple[str, str]]] = []
            seen_levels: set[int] = set()
            for row in sorted(
                run_rows,
                key=lambda item: int(item["event_index"]),
            ):
                level = int(row["level"])
                if current_level is None:
                    current_level = level
                if level != current_level:
                    if current_actions:
                        completed_levels.append(current_actions)
                    current_level = level
                    current_actions = []
                if level not in seen_levels:
                    seen_levels.add(level)
                    history = _trim_level_history(completed_levels, tail)
                    if gate_passes(history):
                        aggregate["gated_injections"] += 1
                        injections_by_game[game] += 1
                        first = canonical_action(row["action"])
                        if is_control(first):
                            aggregate["control_first"] += 1
                            frequency = rank_actions(
                                history,
                                mode="frequency",
                            )
                            ucb = rank_actions(
                                history,
                                mode="bayesian_ucb",
                            )
                            dominance = rank_actions(
                                history,
                                mode="bayesian_ucb_dominance",
                            )
                            baseline_hit = first in frequency
                            ucb_hit = first in ucb
                            dominance_hit = first in dominance
                            aggregate["frequency_top3_hits"] += int(
                                baseline_hit
                            )
                            aggregate["ucb_top3_hits"] += int(ucb_hit)
                            baseline_by_game[game] += int(baseline_hit)
                            hits_by_game[game] += int(ucb_hit)
                            effective = str(row["effect"]) in SUCCESS_EFFECTS
                            aggregate["frequency_effective_hits"] += int(
                                baseline_hit and effective
                            )
                            aggregate["ucb_effective_hits"] += int(
                                ucb_hit and effective
                            )
                            aggregate["dominance_top3_hits"] += int(
                                dominance_hit
                            )
                            aggregate["dominance_effective_hits"] += int(
                                dominance_hit and effective
                            )
                            if dominance != frequency:
                                aggregate[
                                    "dominance_set_changed_injections"
                                ] += 1
                            if dominance != ucb:
                                aggregate[
                                    "dominance_frequency_fallbacks"
                                ] += 1
                            if frequency != ucb:
                                aggregate["set_changed_injections"] += 1
                                aggregate["set_change_hits_gained"] += int(
                                    ucb_hit and not baseline_hit
                                )
                                aggregate["set_change_hits_lost"] += int(
                                    baseline_hit and not ucb_hit
                                )
                                counts, successes, total = (
                                    action_statistics(history)
                                )

                                def posterior(action: str) -> tuple[
                                    float,
                                    float,
                                ]:
                                    calls = counts[action]
                                    alpha = (
                                        successes[action]
                                        + JEFFREYS_ALPHA
                                    )
                                    beta = (
                                        calls
                                        - successes[action]
                                        + JEFFREYS_BETA
                                    )
                                    posterior_total = alpha + beta
                                    mean = alpha / posterior_total
                                    variance = (
                                        alpha
                                        * beta
                                        / (
                                            posterior_total
                                            * posterior_total
                                            * (posterior_total + 1.0)
                                        )
                                    )
                                    return (
                                        mean,
                                        mean
                                        + EXPLORATION_Z
                                        * math.sqrt(variance),
                                    )

                                added = [
                                    action
                                    for action in ucb
                                    if action not in frequency
                                ]
                                removed = [
                                    action
                                    for action in frequency
                                    if action not in ucb
                                ]
                                changed_examples.append(
                                    {
                                        "game": game,
                                        "level": level,
                                        "first_action": first,
                                        "frequency_top3": frequency,
                                        "ucb_top3": ucb,
                                        "frequency_hit": baseline_hit,
                                        "ucb_hit": ucb_hit,
                                        "added": {
                                            action: {
                                                "calls": counts[action],
                                                "successes": successes[action],
                                                "posterior_mean": posterior(
                                                    action
                                                )[0],
                                                "ucb_score": posterior(
                                                    action
                                                )[1],
                                            }
                                            for action in added
                                        },
                                        "removed": {
                                            action: {
                                                "calls": counts[action],
                                                "successes": successes[action],
                                                "posterior_mean": posterior(
                                                    action
                                                )[0],
                                                "ucb_score": posterior(
                                                    action
                                                )[1],
                                            }
                                            for action in removed
                                        },
                                        "total_actions": total,
                                    }
                                )
                    else:
                        aggregate["ungated_injections"] += 1
                current_actions.append(
                    (str(row["action"]), str(row["effect"]))
                )

        per_game_delta = {
            game: float(hits_by_game[game] - baseline_by_game[game])
            for game in sorted(set(game_by_run.values()))
        }
        aggregate.update(
            {
                "tail_actions_per_level": tail,
                "games": len(per_game_delta),
                "games_with_injections": len(injections_by_game),
                "top3_hit_delta": (
                    aggregate["ucb_top3_hits"]
                    - aggregate["frequency_top3_hits"]
                ),
                "effective_hit_delta": (
                    aggregate["ucb_effective_hits"]
                    - aggregate["frequency_effective_hits"]
                ),
                "dominance_top3_delta_vs_ucb": (
                    aggregate["dominance_top3_hits"]
                    - aggregate["ucb_top3_hits"]
                ),
                "dominance_effective_delta_vs_ucb": (
                    aggregate["dominance_effective_hits"]
                    - aggregate["ucb_effective_hits"]
                ),
                "top3_rate_frequency": (
                    aggregate["frequency_top3_hits"]
                    / aggregate["control_first"]
                    if aggregate["control_first"]
                    else 0.0
                ),
                "top3_rate_ucb": (
                    aggregate["ucb_top3_hits"]
                    / aggregate["control_first"]
                    if aggregate["control_first"]
                    else 0.0
                ),
                "paired_game_wins": sum(
                    value > 0 for value in per_game_delta.values()
                ),
                "paired_game_losses": sum(
                    value < 0 for value in per_game_delta.values()
                ),
                "paired_game_ties": sum(
                    value == 0 for value in per_game_delta.values()
                ),
                "paired_game_delta_lower95": _bootstrap_lower(
                    per_game_delta
                ),
                "changed_examples": changed_examples,
            }
        )
        output[str(tail)] = aggregate
    return {
        "events_dir": str(path),
        "runs": len(by_run),
        "games": len(set(game_by_run.values())),
        "transitions": len(rows),
        "tails": output,
    }


def build_report() -> dict[str, Any]:
    datasets = {
        name: evaluate_dataset(path)
        for name, path in DATASETS.items()
        if path.is_dir()
    }
    regressions = []
    dominance_regressions = []
    fallback_reductions = []
    for name, dataset in datasets.items():
        for tail, row in dataset["tails"].items():
            if (
                int(row["top3_hit_delta"]) < 0
                or int(row["effective_hit_delta"]) < 0
            ):
                regressions.append(
                    {
                        "dataset": name,
                        "tail": tail,
                        "top3_hit_delta": row["top3_hit_delta"],
                        "effective_hit_delta": row["effective_hit_delta"],
                    }
                )
            if (
                int(row["dominance_top3_delta_vs_ucb"]) < 0
                or int(row["dominance_effective_delta_vs_ucb"]) < 0
            ):
                dominance_regressions.append(
                    {
                        "dataset": name,
                        "tail": tail,
                        "top3_delta_vs_ucb": row[
                            "dominance_top3_delta_vs_ucb"
                        ],
                        "effective_delta_vs_ucb": row[
                            "dominance_effective_delta_vs_ucb"
                        ],
                    }
                )
            if (
                int(row["dominance_set_changed_injections"])
                < int(row["set_changed_injections"])
            ):
                fallback_reductions.append(
                    {
                        "dataset": name,
                        "tail": tail,
                        "changed_before": row["set_changed_injections"],
                        "changed_after": row[
                            "dominance_set_changed_injections"
                        ],
                    }
                )
    memory_on_tail30_hits = int(
        datasets["memory_on_v6"]["tails"]["30"]["dominance_top3_hits"]
    )
    dominance_keep = bool(
        not dominance_regressions
        and fallback_reductions
        and memory_on_tail30_hits >= 11
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "ranking": {
            "baseline": "frequency",
            "treatment": "Jeffreys posterior mean + 0.5 posterior SD",
            "prior": "Beta(0.5, 0.5)",
            "exploration_z": EXPLORATION_Z,
            "gate_unchanged": (
                "frequency-ranked top3 Dirichlet posterior mass >= 0.8"
            ),
            "minimum_actions": MIN_ACTIONS,
        },
        "datasets": datasets,
        "regressions": regressions,
        "dominance_regressions": dominance_regressions,
        "fallback_reductions": fallback_reductions,
        "decision": {
            "integrate_in_safe_profile": not regressions,
            "retain_frequency_control": True,
            "reason": (
                "No observed dataset/tail slice regresses in top3 or "
                "effective hits. The unchanged frequency-mass gate keeps "
                "injection eligibility and count identical to the control."
                if not regressions
                else "At least one observed slice regresses."
            ),
            "integrate_posterior_dominance_gate": dominance_keep,
            "memory_on_tail30_dominance_hits": memory_on_tail30_hits,
            "posterior_dominance_reason": (
                "The dominance gate preserves every observed UCB hit, keeps "
                "the memory-on 30-action gain, and reduces behavior-changing "
                "injections."
                if dominance_keep
                else "The dominance gate does not satisfy every retention "
                "and reduction condition."
            ),
        },
        "claim_boundary": (
            "Observed public and memory-dev trajectory audit only. Matching "
            "the recorded next control is not model adoption, causal uplift, "
            "complete-game performance, or hidden-score evidence."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 Top3 Success-UCB Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "The existing frequency-mass gate is unchanged. Only the ordering of "
        "the emitted top-three candidate set changes.",
        "",
    ]
    for name, dataset in report["datasets"].items():
        lines.extend(
            [
                f"## {name}",
                "",
                f"- Runs: `{dataset['runs']}`",
                f"- Games: `{dataset['games']}`",
                f"- Transitions: `{dataset['transitions']}`",
                "",
                "| Tail/level | Gated injections | Frequency hits | UCB hits | "
                "Delta | Effective delta | Dominance hits | Vs UCB | "
                "Changed UCB -> dominance | Paired W/L/T | Lower 95% |",
                "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for tail, row in dataset["tails"].items():
            lines.append(
                f"| {tail} | {row['gated_injections']} | "
                f"{row['frequency_top3_hits']} | {row['ucb_top3_hits']} | "
                f"{row['top3_hit_delta']:+d} | "
                f"{row['effective_hit_delta']:+d} | "
                f"{row['dominance_top3_hits']} | "
                f"{row['dominance_top3_delta_vs_ucb']:+d} | "
                f"{row['set_changed_injections']} -> "
                f"{row['dominance_set_changed_injections']} | "
                f"{row['paired_game_wins']}/"
                f"{row['paired_game_losses']}/"
                f"{row['paired_game_ties']} | "
                f"{row['paired_game_delta_lower95']:+.3f} |"
            )
        lines.append("")
    lines.extend(
        [
            "## Changed gated injections",
            "",
            "| Dataset | Tail | Game | Level | First | Frequency top3 | "
            "UCB top3 | Freq hit | UCB hit |",
            "|---|---:|---|---:|---|---|---|---:|---:|",
        ]
    )
    for name, dataset in report["datasets"].items():
        for tail, row in dataset["tails"].items():
            for example in row.get("changed_examples", []):
                lines.append(
                    f"| {name} | {tail} | {example['game']} | "
                    f"{example['level']} | {example['first_action']} | "
                    f"{example['frequency_top3']} | "
                    f"{example['ucb_top3']} | "
                    f"{example['frequency_hit']} | "
                    f"{example['ucb_hit']} |"
                )
    lines.append("")
    lines.extend(
        [
            "## Decision",
            "",
            report["decision"]["reason"],
            "",
        ]
    )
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
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "regressions": report["regressions"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
