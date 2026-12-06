"""Fail-closed score and telemetry gate for the minimal P0 top3 pair."""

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
    / "p0_top3_minimal_4p.json"
)
DEFAULT_JSON = ROOT / "research" / "ARC3_P0_TOP3_GATE_REPORT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_P0_TOP3_GATE_REPORT.md"


def _int(value: Any) -> int | None:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return None


def memory_telemetry_checks(
    telemetry: dict[str, Any] | None,
) -> dict[str, bool]:
    telemetry = telemetry or {}
    control = (telemetry.get("control") or {}).get("memory") or {}
    treatment = (telemetry.get("top3_on") or {}).get("memory") or {}
    treatment_injections = _int(
        treatment.get("active_injection_prompts")
    )
    control_injections = _int(
        control.get("active_injection_prompts")
    )
    control_block = _int(control.get("max_block_chars"))
    treatment_block = _int(treatment.get("max_block_chars"))
    return {
        "control_memory_installed": (
            bool(control.get("installed")) and bool(control.get("enabled"))
        ),
        "treatment_memory_installed": (
            bool(treatment.get("installed")) and bool(treatment.get("enabled"))
        ),
        "control_prior_off": control.get("action_prior") is False,
        "treatment_prior_on": treatment.get("action_prior") is True,
        "treatment_limit_three": treatment.get("action_prior_limit") == 3,
        "treatment_gate_thirty": (
            treatment.get("action_prior_min_actions") == 30
        ),
        "control_never_injects_prior": control_injections == 0,
        "treatment_injects_prior": (
            treatment_injections is not None
            and treatment_injections >= 1
        ),
        "control_block_bounded": (
            control_block is not None and 0 < control_block <= 8000
        ),
        "treatment_block_bounded": (
            treatment_block is not None and 0 < treatment_block <= 8000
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
    expected = {"control", "top3_on"}
    if set(records_by_arm) != expected:
        raise ValueError(
            f"arm mismatch: expected {sorted(expected)}, "
            f"got {sorted(records_by_arm)}"
        )
    panel = PanelRegistry.load().get(panel_name)
    comparison = evaluate_comparison(
        records_by_arm["control"],
        records_by_arm["top3_on"],
        panel,
        minimum_passes=minimum_passes,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )
    telemetry_checks = memory_telemetry_checks(telemetry)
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
            "selected_finalist": "top3_on" if promotion_ready else None,
            "score_gate_supported": bool(comparison["promotion_ready"]),
            "top3_prior_supported": promotion_ready,
        },
        "claim_boundary": (
            "Matched diagnostic report only. Promotion additionally requires "
            "the memory telemetry checks, the sample-size gate, and explicit "
            "user approval before remote scoring."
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
    for arm in ("control", "top3_on"):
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
        "# ARC-AGI-3 P0 Top3 Gate",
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
