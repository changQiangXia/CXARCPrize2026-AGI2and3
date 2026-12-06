"""Evaluate the preregistered phase-guard factorial."""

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
MATRIX = ROOT / "kaggle_kernels" / "arc3_phase_guard_arms" / "matrix_manifest.json"
PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "phase_guard_factorial_4p.json"
)
DEFAULT_JSON = ROOT / "research" / "ARC3_PHASE_GUARD_GATE_REPORT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_PHASE_GUARD_GATE_REPORT.md"


def _key(control: str, treatment: str) -> str:
    return f"{control}__vs__{treatment}"


def build_records_report(
    records_by_arm: dict[str, list[RunRecord]],
    *,
    panel_name: str = "stable_screen",
    minimum_passes: int = 4,
    bootstrap_iterations: int = 5000,
    seed: int = 0,
) -> dict[str, Any]:
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    expected = set(matrix["arms"])
    if set(records_by_arm) != expected:
        raise ValueError(
            f"arm mismatch: expected {sorted(expected)}, "
            f"got {sorted(records_by_arm)}"
        )
    panel = PanelRegistry.load().get(panel_name)
    comparisons = {}
    for control, treatment in matrix["experiment"]["comparisons"]:
        comparisons[_key(control, treatment)] = evaluate_comparison(
            records_by_arm[control],
            records_by_arm[treatment],
            panel,
            minimum_passes=minimum_passes,
            bootstrap_iterations=bootstrap_iterations,
            seed=seed,
        )
    isolated = comparisons[_key("probe_guard_off", "probe_guard_on")]
    after_retry = comparisons[_key("retry_guard_off", "retry_guard_on")]
    retry_control = comparisons[_key("probe_guard_off", "retry_guard_off")]
    retry_after_guard = comparisons[_key("probe_guard_on", "retry_guard_on")]
    if (
        retry_control["promotion_ready"]
        and after_retry["promotion_ready"]
    ):
        selected = "retry_guard_on"
    elif retry_control["promotion_ready"]:
        selected = "retry_guard_off"
    elif isolated["promotion_ready"]:
        selected = "probe_guard_on"
    else:
        selected = None
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "panel": panel_name,
        "minimum_passes": minimum_passes,
        "comparisons": comparisons,
        "decision": {
            "selected_finalist": selected,
            "phase_guard_isolated_supported": isolated["promotion_ready"],
            "phase_guard_after_retry_supported": after_retry[
                "promotion_ready"
            ],
            "retry_control_supported": retry_control["promotion_ready"],
            "retry_after_guard_supported": retry_after_guard[
                "promotion_ready"
            ],
        },
        "claim_boundary": (
            "Matched factorial report only. Any finalist still requires the "
            "predeclared sample-size and safety gates."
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
    for arm, detail in manifest["arms"].items():
        run_dirs = [Path(path) for path in detail["run_dirs"]]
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
        panel_name=str(manifest.get("panel") or plan["shared"]["panel"]),
        minimum_passes=passes,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC-AGI-3 Phase-Guard Gate",
        "",
        f"Created: `{report['created_at']}`",
        "",
        report["claim_boundary"],
        "",
        "| Comparison | Delta RHAE | CI95 | Delta levels | Verdict | "
        "Safe | Promotion ready |",
        "|---|---:|---:|---:|---|---:|---:|",
    ]
    for name, row in report["comparisons"].items():
        lines.append(
            f"| `{name}` | {row['delta_rhae']:+.3f} | "
            f"[{row['delta_ci95'][0]:+.3f}, "
            f"{row['delta_ci95'][1]:+.3f}] | "
            f"{row['delta_levels']:+.3f} | {row['verdict']} | "
            f"{row['safety']['safe']} | {row['promotion_ready']} |"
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
