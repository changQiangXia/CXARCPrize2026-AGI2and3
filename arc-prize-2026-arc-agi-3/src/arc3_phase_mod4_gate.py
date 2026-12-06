"""Fail-closed score and telemetry gate for the mod-4 key diagnostic."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_lab.experiments import RunRecord, records_from_run_dirs
from src.arc3_lab.panels import PanelRegistry
from src.arc3_minimal_arm_gate import evaluate_comparison


ROOT = Path(__file__).resolve().parents[1]
PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "phase_mod4_diagnostic_4p.json"
)
DEFAULT_JSON = ROOT / "research" / "ARC3_PHASE_MOD4_GATE_REPORT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_PHASE_MOD4_GATE_REPORT.md"


def phase_telemetry_checks(
    telemetry: dict[str, Any] | None,
) -> dict[str, bool]:
    telemetry = telemetry or {}
    control = telemetry.get("control") or {}
    treatment = telemetry.get("action_phase4") or {}
    control_config = control.get("config") or {}
    control_state = control.get("state") or {}
    control_metrics = control.get("metrics") or {}
    treatment_config = treatment.get("config") or {}
    treatment_state = treatment.get("state") or {}
    treatment_metrics = treatment.get("metrics") or {}

    def bool_field(mapping: dict[str, Any], name: str, expected: bool) -> bool:
        return bool(mapping.get(name)) is expected

    def int_field(
        mapping: dict[str, Any],
        name: str,
        *,
        maximum: int | None = None,
        minimum: int | None = None,
    ) -> bool:
        try:
            value = int(mapping.get(name))
        except (TypeError, ValueError):
            return False
        return (
            (maximum is None or value <= maximum)
            and (minimum is None or value >= minimum)
        )

    def metric_int(metrics: dict[str, Any], name: str) -> int | None:
        try:
            value = int(metrics.get(name) or 0)
        except (TypeError, ValueError):
            return None
        return max(0, value)

    treatment_blocks = metric_int(
        treatment_metrics,
        "phase_failure_blocks",
    )
    treatment_overrides = metric_int(
        treatment_metrics,
        "phase_failure_overrides",
    )
    treatment_successful_overrides = metric_int(
        treatment_metrics,
        "phase_failure_successful_overrides",
    )
    return {
        "control_context_mode": (
            control_config.get("phase_failure_key_mode") == "context"
        ),
        "treatment_action_phase_mode": (
            treatment_config.get("phase_failure_key_mode") == "action_phase"
        ),
        "treatment_period_four": (
            treatment_config.get("phase_failure_phase_period") == 4
        ),
        "control_history_three": (
            control_config.get("phase_failure_history") == 3
        ),
        "treatment_history_three": (
            treatment_config.get("phase_failure_history") == 3
        ),
        "control_keys_bounded": int_field(
            control_state,
            "phase_failure_keys",
            maximum=128,
            minimum=0,
        ),
        "treatment_keys_bounded": int_field(
            treatment_state,
            "phase_failure_keys",
            maximum=128,
            minimum=0,
        ),
        "treatment_blocks_observed": (
            treatment_blocks is not None and treatment_blocks >= 1
        ),
        "override_count_valid": (
            treatment_successful_overrides is not None
            and treatment_overrides is not None
            and treatment_blocks is not None
            and treatment_successful_overrides
            <= treatment_overrides
            <= treatment_blocks
        ),
        "hints_inactive": (
            bool_field(
                control_config,
                "phase_failure_hints",
                False,
            )
            and bool_field(
                treatment_config,
                "phase_failure_hints",
                False,
            )
        ),
        "latch_inactive": (
            bool_field(
                control_config,
                "immediate_repeat_latch",
                False,
            )
            and bool_field(
                treatment_config,
                "immediate_repeat_latch",
                False,
            )
        ),
        "first_action_guard_inactive": (
            bool_field(
                control_config,
                "first_action_guard",
                False,
            )
            and bool_field(
                treatment_config,
                "first_action_guard",
                False,
            )
        ),
        "hint_metrics_zero": all(
            value == 0
            for value in (
                metric_int(
                    control_metrics,
                    "phase_failure_witness_hints",
                ),
                metric_int(
                    control_metrics,
                    "phase_failure_fallback_hints",
                ),
                metric_int(
                    treatment_metrics,
                    "phase_failure_witness_hints",
                ),
                metric_int(
                    treatment_metrics,
                    "phase_failure_fallback_hints",
                ),
            )
        ),
    }


def build_records_report(
    records_by_arm: dict[str, list[RunRecord]],
    *,
    telemetry: dict[str, Any] | None,
    panel_name: str = "stable_screen",
    minimum_passes: int = 4,
    bootstrap_iterations: int = 5000,
    seed: int = 0,
) -> dict[str, Any]:
    expected = {"control", "action_phase4"}
    if set(records_by_arm) != expected:
        raise ValueError(
            f"arm mismatch: expected {sorted(expected)}, "
            f"got {sorted(records_by_arm)}"
        )
    panel = PanelRegistry.load().get(panel_name)
    comparison = evaluate_comparison(
        records_by_arm["control"],
        records_by_arm["action_phase4"],
        panel,
        minimum_passes=minimum_passes,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )
    telemetry_checks = phase_telemetry_checks(telemetry)
    telemetry_ok = all(telemetry_checks.values())
    promotion_ready = bool(comparison["promotion_ready"]) and telemetry_ok
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "panel": panel_name,
        "minimum_passes": minimum_passes,
        "comparison": comparison,
        "telemetry_checks": telemetry_checks,
        "telemetry_ok": telemetry_ok,
        "decision": {
            "selected_finalist": (
                "action_phase4" if promotion_ready else None
            ),
            "score_gate_supported": bool(comparison["promotion_ready"]),
            "mod4_supported": promotion_ready,
            "control_key": "context",
            "treatment_key": "action_phase_mod4",
        },
        "claim_boundary": (
            "Matched diagnostic report only. Promotion additionally requires "
            "the telemetry checks, sample-size gate, and explicit user "
            "approval for any remote run or submission."
        ),
    }


def build_report_from_manifest(
    manifest_path: Path,
    *,
    bootstrap_iterations: int = 5000,
    seed: int = 0,
) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    passes = int(plan["shared"]["target_passes_per_arm"])
    records = {}
    for arm in ("control", "action_phase4"):
        detail = (manifest.get("arms") or {}).get(arm) or {}
        run_dirs = [Path(path) for path in detail.get("run_dirs", [])]
        if len(run_dirs) != passes:
            raise ValueError(
                f"{arm} has {len(run_dirs)} run directories; expected {passes}"
            )
        if not all(path.is_dir() for path in run_dirs):
            raise FileNotFoundError(
                f"missing {arm} run directories: "
                f"{[str(path) for path in run_dirs if not path.is_dir()]}"
            )
        records[arm] = records_from_run_dirs(run_dirs)
    return build_records_report(
        records,
        telemetry=manifest.get("telemetry"),
        panel_name=str(manifest.get("panel") or plan["shared"]["panel"]),
        minimum_passes=passes,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )


def render_markdown(report: dict[str, Any]) -> str:
    comparison = report["comparison"]
    lines = [
        "# ARC-AGI-3 Mod-4 Phase-Key Gate",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Delta RHAE | {comparison['delta_rhae']:+.3f} |",
        f"| CI95 | [{comparison['delta_ci95'][0]:+.3f}, "
        f"{comparison['delta_ci95'][1]:+.3f}] |",
        f"| Delta levels | {comparison['delta_levels']:+.3f} |",
        f"| Safe | {comparison['safety']['safe']} |",
        f"| Score promotion | {comparison['promotion_ready']} |",
        f"| Telemetry valid | {report['telemetry_ok']} |",
        f"| Selected finalist | {report['decision']['selected_finalist']} |",
        "",
        "## Telemetry checks",
        "",
    ]
    for name, ok in report["telemetry_checks"].items():
        lines.append(f"- `{name}`: `{ok}`")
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
    args.output_markdown.parent.mkdir(parents=True, exist_ok=True)
    args.output_markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["decision"], indent=2))


if __name__ == "__main__":
    main()
