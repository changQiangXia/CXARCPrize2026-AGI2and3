"""Matched-fresh-first simulation of base priority versus Form-D1."""

from __future__ import annotations

import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_scheduler_sim import (
    KaplanMeierByLevel,
    load_run_profiles,
    public_records,
    simulate_policy,
)
from src.audit_arc3_coverage_scheduler import expand_profiles


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN = ROOT / "remote_outputs" / "candidate_duck_dprime_v7"
DEFAULT_PUBLIC = ROOT / "research" / "public_audit_100.json"
DEFAULT_JSON = ROOT / "research" / "ARC3_FORM_SCHEDULER_AUDIT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_FORM_SCHEDULER_AUDIT.md"
HORIZONS = (7_200, 21_600, 32_400)


def _completion_probabilities(
    simulation: dict[str, Any],
    base_profiles: list[Any],
    estimators: dict[str, KaplanMeierByLevel],
) -> list[float]:
    result = []
    for index, row in enumerate(simulation["per_game"]):
        source = base_profiles[index % len(base_profiles)]
        actions = source.actions_since_level + row["actions_added"]
        result.append(
            estimators[source.short_game_id].completed_by(
                source.level - 1,
                actions,
            )
        )
    return result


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
    policies = (
        ("base_fresh", "base_fresh"),
        ("form_fresh", "form_fresh"),
        ("base_no_fresh", "base"),
        ("form_no_fresh", "form"),
        ("dprime", "dprime"),
    )
    windows = {}
    for horizon in HORIZONS:
        results = {}
        for name, policy in policies:
            simulation = simulate_policy(
                profiles,
                policy=policy,
                horizon_seconds=float(horizon),
                slots=10,
            )
            probabilities = _completion_probabilities(
                simulation,
                base_profiles,
                estimators,
            )
            active = sorted(
                row["active_seconds"] for row in simulation["per_game"]
            )
            results[name] = {
                "started_games": sum(
                    row["admissions"] > 0
                    for row in simulation["per_game"]
                ),
                "handovers": simulation["handovers"],
                "min_active_seconds": simulation["min_active_seconds"],
                "median_active_seconds": statistics.median(active),
                "projected_current_level_completions": sum(probabilities),
                "projected_p50_coverage": sum(
                    probability >= 0.5 for probability in probabilities
                ),
                "projected_p25_coverage": sum(
                    probability >= 0.25 for probability in probabilities
                ),
            }
        windows[str(horizon)] = results
    terminal = windows[str(HORIZONS[-1])]
    delta = (
        terminal["form_fresh"]["projected_current_level_completions"]
        - terminal["base_fresh"]["projected_current_level_completions"]
    )
    no_admission_loss = (
        terminal["form_fresh"]["started_games"]
        >= terminal["base_fresh"]["started_games"]
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(run_dir),
        "base_profiles": len(base_profiles),
        "simulated_games": len(profiles),
        "windows": windows,
        "terminal_form_delta": delta,
        "decision": (
            "candidate_for_matched_remote_test"
            if delta >= 1.0 and no_admission_loss
            else "reject_no_terminal_increment"
        ),
        "limitation": (
            "E3 rate simulation with replicated public profiles and "
            "leave-one-game-out Kaplan-Meier completion proxy. Not hidden RHAE."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC-AGI-3 Form-D1 Scheduler Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["limitation"],
        "",
        "| Horizon | Policy | Started | Projected levels | P50 | P25 | Handovers | Min active |",
        "|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for horizon, policies in report["windows"].items():
        for name, row in policies.items():
            lines.append(
                f"| {horizon} | {name} | {row['started_games']}/"
                f"{report['simulated_games']} | "
                f"{row['projected_current_level_completions']:.2f} | "
                f"{row['projected_p50_coverage']} | "
                f"{row['projected_p25_coverage']} | "
                f"{row['handovers']} | {row['min_active_seconds']:.0f}s |"
            )
    lines.extend(
        [
            "",
            "## Decision",
            "",
            f"Terminal Form-D1 delta versus matched fresh-first base: "
            f"`{report['terminal_form_delta']:+.2f}` projected levels.",
            "",
            f"Decision: `{report['decision']}`.",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    report = build_report()
    DEFAULT_JSON.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    DEFAULT_MARKDOWN.write_text(
        render_markdown(report) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
