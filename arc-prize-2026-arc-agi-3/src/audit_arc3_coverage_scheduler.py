"""Scale the coverage-first scheduler simulation to 110 game slots."""

from __future__ import annotations

import json
import statistics
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_scheduler_sim import (
    KaplanMeierByLevel,
    load_run_profiles,
    public_records,
    simulate_policy,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN = ROOT / "remote_outputs" / "candidate_duck_dprime_v7"
DEFAULT_PUBLIC = ROOT / "research" / "public_audit_100.json"
DEFAULT_JSON = ROOT / "research" / "ARC3_COVERAGE_SCHEDULER_AUDIT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_COVERAGE_SCHEDULER_AUDIT.md"
HORIZONS = (7_200, 21_600, 32_400)


def expand_profiles(profiles: list[Any], target_games: int = 110) -> list[Any]:
    expanded = []
    for index in range(target_games):
        source = profiles[index % len(profiles)]
        expanded.append(
            replace(
                source,
                game_id=f"{source.game_id}-coverage{index}",
                short_game_id=f"{source.short_game_id}coverage{index}",
            )
        )
    return expanded


def _project_completion(
    simulation: dict[str, Any],
    base_profiles: list[Any],
    estimators: dict[str, KaplanMeierByLevel],
) -> list[float]:
    probabilities = []
    for index, row in enumerate(simulation["per_game"]):
        source = base_profiles[index % len(base_profiles)]
        actions = source.actions_since_level + row["actions_added"]
        probabilities.append(
            estimators[source.short_game_id].completed_by(
                source.level - 1,
                actions,
            )
        )
    return probabilities


def build_report(
    run_dir: Path = DEFAULT_RUN,
    public_path: Path = DEFAULT_PUBLIC,
) -> dict[str, Any]:
    base_profiles = load_run_profiles(run_dir)
    profiles = expand_profiles(base_profiles)
    records = public_records(public_path)
    estimators = {
        profile.short_game_id: KaplanMeierByLevel(
            records,
            exclude_game=profile.short_game_id,
        )
        for profile in base_profiles
    }
    cases = (
        ("fcfs", "fcfs", None),
        ("base_priority", "base", None),
        ("level1_floor", "level1_floor", None),
        ("coverage_fcfs_300", "coverage_fcfs", 300.0),
        ("coverage_fcfs_600", "coverage_fcfs", 600.0),
        ("coverage_dprime_300", "coverage_dprime", 300.0),
        ("coverage_dprime_600", "coverage_dprime", 600.0),
    )
    windows = {}
    floor_sensitivity = {}
    for horizon in HORIZONS:
        results = {}
        for name, policy, slice_seconds in cases:
            simulation = simulate_policy(
                profiles,
                policy=policy,
                horizon_seconds=float(horizon),
                slots=10,
                slice_seconds=slice_seconds,
            )
            probabilities = _project_completion(
                simulation,
                base_profiles,
                estimators,
            )
            active = sorted(
                row["active_seconds"] for row in simulation["per_game"]
            )
            results[name] = {
                "all_started": simulation["all_started"],
                "started_games": sum(
                    row["admissions"] > 0
                    for row in simulation["per_game"]
                ),
                "min_active_seconds": simulation["min_active_seconds"],
                "median_active_seconds": statistics.median(active),
                "handovers": simulation["handovers"],
                "projected_current_level_completions": sum(probabilities),
                "projected_p50_coverage": sum(
                    probability >= 0.5 for probability in probabilities
                ),
                "projected_p25_coverage": sum(
                    probability >= 0.25 for probability in probabilities
                ),
            }
        windows[str(horizon)] = results
        floor_results = {}
        for floor in (250.0, 500.0, 750.0, 1_000.0, 1_500.0, 2_500.0, 5_000.0):
            simulation = simulate_policy(
                profiles,
                policy="level1_floor",
                horizon_seconds=float(horizon),
                slots=10,
                level1_floor_value=floor,
            )
            probabilities = _project_completion(
                simulation,
                base_profiles,
                estimators,
            )
            floor_results[str(int(floor))] = {
                "started_games": sum(
                    row["admissions"] > 0
                    for row in simulation["per_game"]
                ),
                "projected_current_level_completions": sum(probabilities),
                "min_active_seconds": simulation["min_active_seconds"],
            }
        floor_sensitivity[str(horizon)] = floor_results
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "evidence_tier": "E3 event-rate simulation with 110 replicated profiles",
        "limitation": (
            "The 15 measured run profiles are replicated to 110 games. Public "
            "Kaplan-Meier completion curves are a scheduling proxy, not hidden "
            "RHAE. The implemented priority floor is a softer approximation of "
            "the simulated hard slices and still requires matched A/B."
        ),
        "run_dir": str(run_dir),
        "base_profiles": len(base_profiles),
        "simulated_games": len(profiles),
        "windows": windows,
        "level1_floor_sensitivity": floor_sensitivity,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC-AGI-3 Coverage Scheduler Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["limitation"],
        "",
        "| Horizon | Policy | Started | Min active | Projected levels | "
        "P50 coverage |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for horizon, policies in report["windows"].items():
        for name, row in policies.items():
            lines.append(
                f"| {horizon} | {name} | {row['started_games']}/"
                f"{report['simulated_games']} | "
                f"{row['min_active_seconds']:.0f}s | "
                f"{row['projected_current_level_completions']:.2f} | "
                f"{row['projected_p50_coverage']} |"
            )
    lines.extend(
        [
            "",
            "## Decision",
            "",
            "Coverage-first slices protect early game admission and improve the "
            "short-horizon completion proxy, but the advantage is approximately "
            "neutral by the full 9-hour horizon. The exact base-priority "
            "simulation includes a separate `level1_floor` arm that mirrors the "
            "candidate's switchable floor. Do not claim a terminal score gain "
            "without matched remote A/B.",
            "",
        ]
    )
    lines.extend(
        [
            "",
            "## Exact level-1 floor sensitivity",
            "",
            "| Horizon | Floor | Started | Projected levels | Min active |",
            "|---:|---:|---:|---:|---:|",
        ]
    )
    for horizon, floors in report["level1_floor_sensitivity"].items():
        for floor, row in floors.items():
            lines.append(
                f"| {horizon} | {floor} | {row['started_games']}/"
                f"{report['simulated_games']} | "
                f"{row['projected_current_level_completions']:.2f} | "
                f"{row['min_active_seconds']:.0f}s |"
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
    print(json.dumps(report["windows"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
