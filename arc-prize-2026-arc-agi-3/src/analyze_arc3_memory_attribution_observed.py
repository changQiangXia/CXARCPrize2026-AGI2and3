"""Summarize completed ARC3 memory-attribution Stage-0 observations."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_lab.experiments import records_from_run_dir
from src.arc3_lab.panels import Panel, PanelRegistry
from src.arc3_memory_attribution_gate import memory_telemetry_checks
from src.arc3_minimal_arm_gate import evaluate_comparison


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "remote_outputs" / "memory_attribution_off_v1_stage0"
MEMORY_ON_DIR = ROOT / "remote_outputs" / "memory_attribution_on_v6_stage0"
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_MEMORY_ATTRIBUTION_OBSERVED10_DIAGNOSTIC.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_MEMORY_ATTRIBUTION_OBSERVED10_DIAGNOSTIC.md"
)


def _log_text(run_dir: Path) -> str:
    log_paths = sorted(run_dir.glob("arc3-memory-attribution-*.log"))
    if len(log_paths) != 1:
        raise RuntimeError(
            f"expected one execution log under {run_dir}, found {log_paths}"
        )
    entries = json.loads(log_paths[0].read_text(encoding="utf-8"))
    return "\n".join(str(entry.get("data", "")) for entry in entries)


def _telemetry(run_dir: Path, *, memory_on: bool) -> dict[str, Any]:
    status = json.loads(
        (run_dir / "solved_level_memory_status.json").read_text(
            encoding="utf-8"
        )
    )
    text = _log_text(run_dir)
    metrics = {
        "levels_recorded": text.count(
            "SOLVED_LEVEL_MEMORY recorded level="
        ),
        "queries": text.count("SOLVED_LEVEL_MEMORY asked level="),
        "rules_captured": text.count(
            "SOLVED_LEVEL_MEMORY rule captured level="
        ),
        "pinned_injections": text.count("SOLVED_LEVEL_MEMORY pinned:"),
    }
    config = status.get("config") or {
        "enabled": False if not memory_on else True
    }
    return {
        "config": config,
        "status": status,
        "metrics": metrics,
    }


def build_report(
    *,
    control_dir: Path = CONTROL_DIR,
    memory_on_dir: Path = MEMORY_ON_DIR,
    bootstrap_iterations: int = 5000,
    seed: int = 0,
) -> dict[str, Any]:
    control = records_from_run_dir(control_dir)
    treatment = records_from_run_dir(memory_on_dir)
    observed_games = tuple(
        sorted({record.game_id for record in [*control, *treatment]})
    )
    observed_panel = Panel(
        name="memory_attribution_observed_10",
        games=observed_games,
        role="posthoc diagnostic only",
        training_allowed=False,
        metadata={
            "posthoc": True,
            "reason": "actual completed run set; not preregistered",
        },
    )
    observed = evaluate_comparison(
        control,
        treatment,
        observed_panel,
        minimum_passes=1,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )
    stable = PanelRegistry.load().get("stable_screen")
    stable_common = tuple(
        game for game in stable.games if game in observed_games
    )
    stable_panel = Panel(
        name="stable_screen_observed_intersection",
        games=stable_common,
        role="posthoc stability diagnostic only",
        training_allowed=False,
        metadata={
            "posthoc": True,
            "source_panel": "stable_screen",
        },
    )
    stable_observed = evaluate_comparison(
        control,
        treatment,
        stable_panel,
        minimum_passes=1,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )
    telemetry = {
        "control": _telemetry(control_dir, memory_on=False),
        "memory_on": _telemetry(memory_on_dir, memory_on=True),
    }
    telemetry_checks = memory_telemetry_checks(telemetry)
    missing_preregistered = sorted(
        set(stable.games) - set(observed_games)
    )
    extras = sorted(set(observed_games) - set(stable.games))
    records_valid = (
        all(record.valid for record in control)
        and all(record.valid for record in treatment)
    )
    observed_safety_checks = {
        **telemetry_checks,
        "panel_complete": observed["safety"]["panel_complete"],
        "records_valid": records_valid,
        "no_level1_coverage_regression": (
            observed["safety"]["level1_game_regressions"] == 0
            and observed["safety"]["level1_coverage_delta"] >= 0
        ),
        "no_game_lost_two_levels": not observed["safety"][
            "any_game_lost_two_levels"
        ],
    }
    preregistered_checks = {
        **observed_safety_checks,
        "panel_complete": not missing_preregistered,
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "control": {
            "kernel": "intoxicatinglips/arc3-memory-attribution-off",
            "version": 1,
            "run_dir": str(control_dir.resolve()),
        },
        "memory_on": {
            "kernel": "intoxicatinglips/arc3-memory-attribution-on",
            "version": 6,
            "run_dir": str(memory_on_dir.resolve()),
        },
        "telemetry": telemetry,
        "preregistered_stage0": {
            "panel": "stable_screen",
            "panel_games": list(stable.games),
            "observed_games": list(observed_games),
            "missing_games": missing_preregistered,
            "extra_games": extras,
            "checks": preregistered_checks,
            "passed": all(preregistered_checks.values()),
            "advance_to_four_passes": False,
            "reason": (
                "Completed games do not match the preregistered stable_screen "
                "panel. Other Stage-0 safety and telemetry checks pass."
            ),
        },
        "posthoc_observed10": {
            "panel_games": list(observed_games),
            "is_preregistered": False,
            "checks": observed_safety_checks,
            "stage0_safety_pass": all(observed_safety_checks.values()),
            "comparison": observed,
        },
        "posthoc_stable_intersection6": {
            "panel_games": list(stable_common),
            "is_preregistered": False,
            "comparison": stable_observed,
        },
        "decision": {
            "formal_stage0_pass": False,
            "advance_to_four_passes": False,
            "memory_on_supported": False,
            "memory_off_rollback_supported": False,
            "reason": (
                "The formal panel-validity gate failed and the one-pass score "
                "signal is negative with a confidence interval crossing zero. "
                "Neither direction is promotion-grade."
            ),
        },
        "claim_boundary": (
            "Completed one-pass Stage-0 observations only. The observed-ten "
            "and stable-intersection comparisons are post hoc, cannot repair "
            "the preregistration mismatch, and do not establish a hidden-score "
            "difference."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    observed = report["posthoc_observed10"]["comparison"]
    stable = report["posthoc_stable_intersection6"]["comparison"]
    pre = report["preregistered_stage0"]
    lines = [
        "# ARC3 Memory Attribution Stage-0 Analysis",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "## Formal gate",
        "",
        f"- Preregistered panel: `{pre['panel']}`",
        f"- Missing games: `{', '.join(pre['missing_games'])}`",
        f"- Extra games: `{', '.join(pre['extra_games'])}`",
        f"- Stage-0 passed: `{pre['passed']}`",
        f"- Advance to four passes: `{pre['advance_to_four_passes']}`",
        "",
        "## Posthoc observed ten",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Control mean RHAE | {observed['control_mean_rhae']:.3f} |",
        f"| Memory-on mean RHAE | {observed['treatment_mean_rhae']:.3f} |",
        f"| Delta RHAE | {observed['delta_rhae']:+.3f} |",
        f"| Delta levels | {observed['delta_levels']:+.3f} |",
        f"| Games W/L/T | {observed['games_won']}/"
        f"{observed['games_lost']}/{observed['games_tied']} |",
        f"| Probability delta > 0 | "
        f"{observed['probability_delta_positive']:.4f} |",
        "",
        "## Posthoc stable intersection",
        "",
        f"Common games: `{', '.join(report['posthoc_stable_intersection6']['panel_games'])}`",
        "",
        f"Delta RHAE: `{stable['delta_rhae']:+.3f}`, "
        f"CI95 `[{stable['delta_ci95'][0]:+.3f}, "
        f"{stable['delta_ci95'][1]:+.3f}]`, "
        f"games W/L/T `{stable['games_won']}/"
        f"{stable['games_lost']}/{stable['games_tied']}`.",
        "",
        "## Decision",
        "",
        "The formal Stage-0 gate does not pass because the actual ten-game run "
        "does not match `stable_screen`. Memory telemetry, record validity, "
        "level-1 coverage, and the no-two-level-loss checks pass.",
        "",
        "The one-pass posthoc score direction is negative, but it is "
        "inconclusive. Do not extend to four passes as though the "
        "preregistered gate passed, and do not claim that memory-off should "
        "replace memory-on.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--control-dir", type=Path, default=CONTROL_DIR)
    parser.add_argument("--memory-on-dir", type=Path, default=MEMORY_ON_DIR)
    parser.add_argument("--bootstrap", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = build_report(
        control_dir=args.control_dir,
        memory_on_dir=args.memory_on_dir,
        bootstrap_iterations=args.bootstrap,
        seed=args.seed,
    )
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["decision"], indent=2))


if __name__ == "__main__":
    main()
