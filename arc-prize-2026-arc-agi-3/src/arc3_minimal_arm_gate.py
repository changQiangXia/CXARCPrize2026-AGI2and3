"""Evaluate the preregistered ARC3 minimal-arm matrix."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from src.arc3_lab.experiments import (
    RunRecord,
    paired_comparison,
    records_from_run_dirs,
)
from src.arc3_lab.panels import Panel, PanelRegistry


ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "kaggle_kernels" / "arc3_minimal_fork_retry_arms" / "matrix_manifest.json"
PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "minimal_fork_retry_stage1_to_stage3.json"
)
DEFAULT_JSON = ROOT / "research" / "ARC3_MINIMAL_ARM_GATE_REPORT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_MINIMAL_ARM_GATE_REPORT.md"


def _valid_records(records: Iterable[RunRecord]) -> list[RunRecord]:
    return [record for record in records if record.valid]


def _per_game(records: Iterable[RunRecord]) -> dict[str, dict[str, float]]:
    grouped: dict[str, list[RunRecord]] = defaultdict(list)
    for record in records:
        if record.valid:
            grouped[record.game_id].append(record)
    output = {}
    for game, rows in grouped.items():
        output[game] = {
            "passes": float(len(rows)),
            "mean_levels": sum(row.levels_completed for row in rows)
            / len(rows),
            "level1_coverage": sum(
                row.levels_completed >= 1 for row in rows
            )
            / len(rows),
        }
    return output


def _first_action_values(
    records: Iterable[RunRecord],
) -> list[float]:
    values = []
    for record in records:
        value = record.metadata.get("first_action_seconds")
        if isinstance(value, (int, float)):
            values.append(float(value))
    return values


def evaluate_comparison(
    control: list[RunRecord],
    treatment: list[RunRecord],
    panel: Panel,
    *,
    minimum_passes: int,
    bootstrap_iterations: int = 5000,
    seed: int = 0,
) -> dict[str, Any]:
    statistical = paired_comparison(
        control,
        treatment,
        panel,
        mde=1.0,
        minimum_passes=minimum_passes,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )
    control_game = _per_game(control)
    treatment_game = _per_game(treatment)
    games = sorted(set(control_game) & set(treatment_game))
    coverage_deltas = {
        game: treatment_game[game]["level1_coverage"]
        - control_game[game]["level1_coverage"]
        for game in games
    }
    levels_lost = {
        game: max(
            0.0,
            control_game[game]["mean_levels"]
            - treatment_game[game]["mean_levels"],
        )
        for game in games
    }
    control_first = _first_action_values(control)
    treatment_first = _first_action_values(treatment)
    invalid_control = sum(not record.valid for record in control)
    invalid_treatment = sum(not record.valid for record in treatment)
    missing = sorted(set(panel.games) - set(games))
    coverage_delta = (
        sum(coverage_deltas.values()) / len(coverage_deltas)
        if coverage_deltas
        else 0.0
    )
    safety = {
        "panel_complete": not missing,
        "missing_games": missing,
        "invalid_control_records": invalid_control,
        "invalid_treatment_records": invalid_treatment,
        "minimum_passes_met": statistical["minimum_passes"]
        >= minimum_passes,
        "level1_coverage_delta": coverage_delta,
        "level1_game_regressions": sum(
            value < 0 for value in coverage_deltas.values()
        ),
        "levels_not_regressed": coverage_delta >= 0,
        "max_game_levels_lost": max(levels_lost.values(), default=0.0),
        "any_game_lost_two_levels": any(
            value >= 2.0 for value in levels_lost.values()
        ),
        "control_first_action_mean_seconds": (
            sum(control_first) / len(control_first)
            if control_first
            else None
        ),
        "treatment_first_action_mean_seconds": (
            sum(treatment_first) / len(treatment_first)
            if treatment_first
            else None
        ),
        "control_first_action_max_seconds": (
            max(control_first) if control_first else None
        ),
        "treatment_first_action_max_seconds": (
            max(treatment_first) if treatment_first else None
        ),
    }
    safety["safe"] = (
        safety["panel_complete"]
        and invalid_control == 0
        and invalid_treatment == 0
        and safety["minimum_passes_met"]
        and safety["levels_not_regressed"]
        and not safety["any_game_lost_two_levels"]
    )
    return {
        **statistical,
        "safety": safety,
        "promotion_ready": (
            statistical["verdict"] == "pass" and safety["safe"]
        ),
        "promotion_blockers": [
            name
            for name, passed in (
                ("statistical_gate", statistical["verdict"] == "pass"),
                ("panel_complete", safety["panel_complete"]),
                ("valid_records", invalid_control == 0 and invalid_treatment == 0),
                ("minimum_passes", safety["minimum_passes_met"]),
                ("level1_coverage", safety["levels_not_regressed"]),
                (
                    "no_game_loses_two_levels",
                    not safety["any_game_lost_two_levels"],
                ),
            )
            if not passed
        ],
    }


def _comparison_key(control: str, treatment: str) -> str:
    return f"{control}__vs__{treatment}"


def build_records_report(
    records_by_arm: dict[str, list[RunRecord]],
    *,
    stage: str,
    panel_name: str = "stable_screen",
    minimum_passes: int,
    matrix_path: Path = MATRIX,
    bootstrap_iterations: int = 5000,
    seed: int = 0,
) -> dict[str, Any]:
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    registry = PanelRegistry.load()
    panel = registry.get(panel_name)
    stage_definition = matrix["stages"].get(stage)
    if stage_definition is None:
        raise ValueError(f"unknown matrix stage: {stage}")
    expected_arms = set(stage_definition["arms"])
    missing_arms = sorted(expected_arms - set(records_by_arm))
    unexpected_arms = sorted(set(records_by_arm) - expected_arms)
    if missing_arms:
        raise ValueError(f"missing stage arms: {missing_arms}")
    if unexpected_arms:
        raise ValueError(f"unexpected stage arms: {unexpected_arms}")
    comparisons = {}
    for control, treatment in stage_definition["comparisons"]:
        comparisons[_comparison_key(control, treatment)] = (
            evaluate_comparison(
                records_by_arm[control],
                records_by_arm[treatment],
                panel,
                minimum_passes=minimum_passes,
                bootstrap_iterations=bootstrap_iterations,
                seed=seed,
            )
        )
    decision = _stage_decision(stage, comparisons)
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        "panel": panel_name,
        "minimum_passes": minimum_passes,
        "arms": sorted(expected_arms),
        "comparisons": comparisons,
        "decision": decision,
        "claim_boundary": (
            "Matched-arm decision report only. Promotion requires every "
            "statistical and safety gate; a remote benchmark without probe "
            "telemetry is not submission-ready."
        ),
    }


def _stage_decision(
    stage: str,
    comparisons: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    if stage == "stage1":
        primary = comparisons[
            _comparison_key("probe_reset_control", "retry_only")
        ]
        selected = "retry_only" if primary["promotion_ready"] else None
        return {
            "selected_finalist": selected,
            "advance_to_stage2": selected is not None,
            "fork_addon_supported": None,
        }
    retry = comparisons[
        _comparison_key("probe_reset_control", "retry_only")
    ]
    fork_addon = comparisons[
        _comparison_key("retry_only", "combined_stack")
    ]
    if retry["promotion_ready"] and fork_addon["promotion_ready"]:
        selected = "combined_stack"
    elif retry["promotion_ready"]:
        selected = "retry_only"
    else:
        selected = None
    return {
        "selected_finalist": selected,
        "advance_to_stage3": selected is not None and stage == "stage2",
        "retry_supported": retry["promotion_ready"],
        "fork_addon_supported": fork_addon["promotion_ready"],
    }


def build_report_from_manifest(
    manifest_path: Path,
    *,
    bootstrap_iterations: int = 5000,
    seed: int = 0,
) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    stage = str(manifest["stage"])
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    if stage == "stage3":
        minimum_passes = int(
            plan["stages"]["stage3"]["target_passes_per_arm"]
        )
    else:
        minimum_passes = int(
            plan["shared"]["target_passes_per_arm"]
        )
    records_by_arm = {}
    for arm, arm_data in manifest["arms"].items():
        run_dirs = [Path(path) for path in arm_data["run_dirs"]]
        if len(run_dirs) != minimum_passes:
            raise ValueError(
                f"{arm} has {len(run_dirs)} run directories; "
                f"expected {minimum_passes}"
            )
        if not all(path.is_dir() for path in run_dirs):
            missing = [str(path) for path in run_dirs if not path.is_dir()]
            raise FileNotFoundError(f"{arm} run directories missing: {missing}")
        records_by_arm[arm] = records_from_run_dirs(run_dirs)
    return build_records_report(
        records_by_arm,
        stage=stage,
        panel_name=str(manifest.get("panel") or "stable_screen"),
        minimum_passes=minimum_passes,
        matrix_path=MATRIX,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# ARC-AGI-3 Minimal Arm Gate: {report['stage']}",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        f"- Panel: `{report['panel']}`",
        f"- Required passes: `{report['minimum_passes']}`",
        f"- Selected finalist: `{report['decision']['selected_finalist']}`",
        "",
        "| Comparison | Delta RHAE | CI95 | Delta levels | Verdict | Safe | "
        "Promotion ready | Blockers |",
        "|---|---:|---:|---:|---|---:|---:|---|",
    ]
    for name, row in report["comparisons"].items():
        blockers = ", ".join(row["promotion_blockers"]) or "-"
        lines.append(
            f"| `{name}` | {row['delta_rhae']:+.3f} | "
            f"[{row['delta_ci95'][0]:+.3f}, "
            f"{row['delta_ci95'][1]:+.3f}] | "
            f"{row['delta_levels']:+.3f} | {row['verdict']} | "
            f"{row['safety']['safe']} | "
            f"{row['promotion_ready']} | {blockers} |"
        )
    lines.extend(["", "## Decision", ""])
    for key, value in report["decision"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--bootstrap", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = build_report_from_manifest(
        args.manifest,
        bootstrap_iterations=args.bootstrap,
        seed=args.seed,
    )
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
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
