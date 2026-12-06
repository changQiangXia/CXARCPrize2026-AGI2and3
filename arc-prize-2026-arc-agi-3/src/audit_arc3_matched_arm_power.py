"""Estimate matched-arm false-positive rate and power on public reruns.

The simulation uses a public 25-game x 20-pass benchmark. For a requested
number of passes per arm, it repeatedly splits each game's runs into two
identical-code arms, computes paired game-cluster deltas, and evaluates the
pre-registered promotion gate. A uniform score shift is then added to the
treatment arm to produce a stylized power curve.

This is a sample-size audit, not a treatment simulation.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK = (
    ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
)
DEFAULT_PANELS = ROOT / "configs" / "arc3_panels.json"
DEFAULT_JSON = ROOT / "research" / "ARC3_MATCHED_ARM_POWER_AUDIT.json"
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_MATCHED_ARM_POWER_AUDIT_20261025.md"
)
DEFAULT_SEED = 20261025
DEFAULT_SPLITS = 5000
DEFAULT_BOOTSTRAPS = 1000
DEFAULT_EFFECTS = (0.0, 0.5, 1.0, 2.0)
PASS_COUNTS = (1, 2, 4, 8)
PANELS = ("stable_screen", "public_full")
CONFIGURED_MARGIN = 1.0


def _load_metric(
    benchmark_path: Path,
    field: str,
) -> dict[str, list[float]]:
    payload = json.loads(benchmark_path.read_text(encoding="utf-8"))
    grouped: dict[str, list[float]] = defaultdict(list)
    for run in payload.get("game_runs", []):
        short_id = str(run["game_id"]).split("-")[0]
        grouped[short_id].append(float(run[field]))
    return dict(grouped)


def simulate(
    scores_by_game: dict[str, list[float]],
    games: list[str],
    *,
    levels_by_game: dict[str, list[float]] | None = None,
    passes_per_arm: int,
    n_splits: int = DEFAULT_SPLITS,
    n_bootstraps: int = DEFAULT_BOOTSTRAPS,
    effects: tuple[float, ...] = DEFAULT_EFFECTS,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    if not games:
        raise ValueError("panel must contain at least one game")
    run_counts = {len(scores_by_game[game]) for game in games}
    if len(run_counts) != 1:
        raise ValueError("every game must have the same number of runs")
    n_runs = run_counts.pop()
    if passes_per_arm < 1 or 2 * passes_per_arm > n_runs:
        raise ValueError(
            f"passes_per_arm={passes_per_arm} cannot be split from {n_runs} runs"
        )
    rng = np.random.default_rng(seed)
    scores = np.broadcast_to(
        np.asarray(
            [scores_by_game[game] for game in games],
            dtype=float,
        ),
        (n_splits, len(games), n_runs),
    ).copy()
    order = rng.random(scores.shape).argsort(axis=2)
    shuffled = np.take_along_axis(scores, order, axis=2)
    levels = None
    if levels_by_game is not None:
        levels = np.broadcast_to(
            np.asarray(
                [levels_by_game[game] for game in games],
                dtype=float,
            ),
            (n_splits, len(games), n_runs),
        ).copy()
        levels = np.take_along_axis(levels, order, axis=2)
    control = shuffled[:, :, :passes_per_arm].mean(axis=2)
    treatment = shuffled[
        :,
        :,
        passes_per_arm : 2 * passes_per_arm,
    ].mean(axis=2)
    bootstrap_indices = rng.integers(
        0,
        len(games),
        size=(n_bootstraps, len(games)),
    )
    level_delta_by_game = None
    level_lower = None
    if levels is not None:
        level_control = levels[:, :, :passes_per_arm].sum(axis=2)
        level_treatment = levels[
            :,
            :,
            passes_per_arm : 2 * passes_per_arm,
        ].sum(axis=2)
        level_delta_by_game = level_treatment - level_control
        level_total_delta = level_delta_by_game.sum(axis=1)
        level_bootstrap_totals = np.stack(
            [
                level_delta_by_game[:, indices].sum(axis=1)
                for indices in bootstrap_indices
            ],
            axis=0,
        )
        level_lower = np.quantile(
            level_bootstrap_totals,
            0.025,
            axis=0,
        )
        level_gate = (level_total_delta >= 2.0) & (level_lower > 0.0)
    else:
        level_total_delta = None
        level_gate = np.zeros(n_splits, dtype=bool)
    effect_rows = {}
    for effect in effects:
        deltas = (
            np.clip(treatment + effect, 0.0, 100.0) - control
        )
        observed = deltas.mean(axis=1)
        bootstrap_means = np.stack(
            [
                deltas[:, indices].mean(axis=1)
                for indices in bootstrap_indices
            ],
            axis=0,
        )
        lower = np.quantile(bootstrap_means, 0.025, axis=0)
        score_gate = (observed >= 1.0) & (lower > 0.0)
        effect_rows[f"{effect:g}"] = {
            "effect": effect,
            "mean_delta": float(observed.mean()),
            "null_or_effect_delta_sd": float(observed.std(ddof=1)),
            "q025": float(np.quantile(observed, 0.025)),
            "q950": float(np.quantile(observed, 0.950)),
            "q975": float(np.quantile(observed, 0.975)),
            "q990": float(np.quantile(observed, 0.990)),
            "gate_lower_positive_only": float(np.mean(lower > 0.0)),
            "gate_margin_050": float(
                np.mean((observed >= 0.5) & (lower > 0.0))
            ),
            "gate_margin_100": float(
                np.mean((observed >= 1.0) & (lower > 0.0))
            ),
            "gate_margin_200": float(
                np.mean((observed >= 2.0) & (lower > 0.0))
            ),
            "level_gate_margin_2": float(np.mean(level_gate)),
            "score_or_level_gate": float(
                np.mean(score_gate | level_gate)
            ),
            "score_and_level_gate": float(
                np.mean(score_gate & level_gate)
            ),
            "mean_cluster_lower": float(lower.mean()),
        }
    null = effect_rows["0"]
    return {
        "panel_games": len(games),
        "runs_per_game": n_runs,
        "passes_per_arm": passes_per_arm,
        "paired_observations": len(games) * passes_per_arm,
        "n_splits": n_splits,
        "n_bootstraps": n_bootstraps,
        "null": {
            "delta_sd": null["null_or_effect_delta_sd"],
            "q950": null["q950"],
            "q990": null["q990"],
            "gate_false_positive": null["gate_margin_100"],
            "lower_only_false_positive": null[
                "gate_lower_positive_only"
            ],
            "level_gate_false_positive": null[
                "level_gate_margin_2"
            ],
            "score_or_level_gate_false_positive": null[
                "score_or_level_gate"
            ],
            "score_and_level_gate_false_positive": null[
                "score_and_level_gate"
            ],
            "level_total_delta_mean": (
                float(level_total_delta.mean())
                if level_total_delta is not None
                else None
            ),
            "level_total_delta_sd": (
                float(level_total_delta.std(ddof=1))
                if level_total_delta is not None
                else None
            ),
        },
        "effects": effect_rows,
    }


def build_report(
    benchmark_path: Path = DEFAULT_BENCHMARK,
    panels_path: Path = DEFAULT_PANELS,
    *,
    n_splits: int = DEFAULT_SPLITS,
    n_bootstraps: int = DEFAULT_BOOTSTRAPS,
    effects: tuple[float, ...] = DEFAULT_EFFECTS,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    scores_by_game = _load_metric(benchmark_path, "final_score")
    levels_by_game = _load_metric(benchmark_path, "levels_completed")
    panels_payload = json.loads(panels_path.read_text(encoding="utf-8"))
    results = {}
    for passes in PASS_COUNTS:
        for panel_name in PANELS:
            games = panels_payload["panels"][panel_name]["games"]
            results[f"{panel_name}_p{passes}"] = simulate(
                scores_by_game,
                games,
                levels_by_game=levels_by_game,
                passes_per_arm=passes,
                n_splits=n_splits,
                n_bootstraps=n_bootstraps,
                effects=effects,
                seed=seed + passes + len(games) * 100,
            )
    stable4 = results["stable_screen_p4"]
    public4 = results["public_full_p4"]
    stable_fp = stable4["null"]["gate_false_positive"]
    stable_level_fp = stable4["null"]["level_gate_false_positive"]
    stable_or_fp = stable4["null"][
        "score_or_level_gate_false_positive"
    ]
    stable_power_one = stable4["effects"]["1"]["gate_margin_100"]
    stable_power_two = stable4["effects"]["2"]["gate_margin_100"]
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "benchmark": str(benchmark_path),
            "panels": str(panels_path),
            "games": len(scores_by_game),
            "runs_per_game": sorted(
                {len(values) for values in scores_by_game.values()}
            ),
            "metric": "final_score",
            "seed": seed,
        },
        "gate_definition": (
            "At least +1.0 paired mean final-score delta and a positive "
            "game-cluster 2.5% bootstrap lower bound."
        ),
        "claim_boundary": (
            "The null uses two disjoint same-code pass subsets from the public "
            "Qwen3.6 Tufa benchmark. The power curve shifts treatment scores "
            "by a uniform amount. This calibrates sample size and gate "
            "behavior; it is not a simulation of fork/retry and not a hidden-"
            "score estimate."
        ),
        "configured_margin": CONFIGURED_MARGIN,
        "results": results,
        "headline": {
            "stable_screen_4p_false_positive": stable4["null"][
                "gate_false_positive"
            ],
            "stable_screen_4p_power_at_plus_0_5": stable4["effects"][
                "0.5"
            ]["gate_margin_100"],
            "stable_screen_4p_power_at_plus_1": stable4["effects"]["1"][
                "gate_margin_100"
            ],
            "stable_screen_4p_power_at_plus_2": stable4["effects"]["2"][
                "gate_margin_100"
            ],
            "stable_screen_4p_level_gate_false_positive": stable_level_fp,
            "stable_screen_4p_score_or_level_false_positive": stable_or_fp,
            "public_full_4p_false_positive": public4["null"][
                "gate_false_positive"
            ],
            "public_full_4p_power_at_plus_1": public4["effects"]["1"][
                "gate_margin_100"
            ],
            "public_full_4p_power_at_plus_2": public4["effects"]["2"][
                "gate_margin_100"
            ],
        },
        "decision": {
            "retain_four_passes": True,
            "rename_mde_to_promotion_margin": True,
            "no_post_hoc_threshold_relaxation": True,
            "score_gate_is_primary": True,
            "completed_levels_cannot_bypass_score_gate": True,
            "reason": (
                "Four passes on the nine-game stable screen control same-code "
                f"false positives at {stable_fp:.1%}, but a true uniform +1 "
                "effect clears the full gate only "
                f"{stable_power_one:.1%} of the time. A +2 effect clears it "
                f"{stable_power_two:.1%} of the time. The +1 threshold is "
                "therefore a promotion margin, not an 80%-power MDE. A near "
                "miss may justify a separately pre-registered confirmation, "
                "but must not trigger post-hoc threshold reduction or "
                "automatic Stage-2 entry. The completed-level gate has a "
                f"{stable_level_fp:.1%} same-code false-positive rate, and "
                "using score and levels as equal OR entries would raise it to "
                f"{stable_or_fp:.1%}. Completed levels therefore remain "
                "supporting and safety evidence, not an alternate score gate."
            ),
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    headline = report["headline"]
    lines = [
        "# ARC-AGI-3 Matched-Arm Sample-Size Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "## Gate",
        "",
        report["gate_definition"],
        "",
        "## Results",
        "",
        "| Panel | Passes/arm | Null delta SD | Null gate FP | "
        "Level FP | OR FP | Power at +0.5 | Power at +1 | Power at +2 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key, row in report["results"].items():
        panel, passes = key.rsplit("_p", 1)
        lines.append(
            f"| `{panel}` | {passes} | "
            f"{row['null']['delta_sd']:.3f} | "
            f"{row['null']['gate_false_positive']:.1%} | "
            f"{row['null']['level_gate_false_positive']:.1%} | "
            f"{row['null']['score_or_level_gate_false_positive']:.1%} | "
            f"{row['effects']['0.5']['gate_margin_100']:.1%} | "
            f"{row['effects']['1']['gate_margin_100']:.1%} | "
            f"{row['effects']['2']['gate_margin_100']:.1%} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            f"- Four-pass `stable_screen` same-code false-positive rate: "
            f"`{headline['stable_screen_4p_false_positive']:.1%}`.",
            f"- Four-pass `stable_screen` power at true `+1`: "
            f"`{headline['stable_screen_4p_power_at_plus_1']:.1%}`.",
            f"- Four-pass `stable_screen` power at true `+2`: "
            f"`{headline['stable_screen_4p_power_at_plus_2']:.1%}`.",
            "- Four-pass `stable_screen` completed-level gate same-code false "
            f"positive: "
            f"`{headline['stable_screen_4p_level_gate_false_positive']:.1%}`.",
            "- Treating score and completed levels as equal OR entries raises "
            "the same-code false-positive rate to "
            f"`{headline['stable_screen_4p_score_or_level_false_positive']:.1%}`.",
            "- Requiring an observed `+1` point estimate creates a conservative "
            "gate exactly at the acceptance margin.",
            "- The plan therefore calls `+1` a promotion margin rather than an "
            "80%-power minimum detectable effect.",
            "- No remote threshold or condition may change after seeing a near "
            "miss. Confirmation, if needed, must be separately pre-registered.",
            "- The score gate is mandatory. Completed levels are supporting "
            "and safety evidence, not an alternate promotion route.",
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
    parser.add_argument("--panels", type=Path, default=DEFAULT_PANELS)
    parser.add_argument("--splits", type=int, default=DEFAULT_SPLITS)
    parser.add_argument("--bootstraps", type=int, default=DEFAULT_BOOTSTRAPS)
    args = parser.parse_args()
    report = build_report(
        args.benchmark,
        args.panels,
        n_splits=args.splits,
        n_bootstraps=args.bootstraps,
    )
    DEFAULT_JSON.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    DEFAULT_MARKDOWN.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["headline"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
