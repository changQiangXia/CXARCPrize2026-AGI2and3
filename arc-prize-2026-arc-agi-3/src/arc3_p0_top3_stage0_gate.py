"""One-pass/arm readiness gate before the four-pass top3 score experiment."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.arc3_lab.experiments import records_from_run_dirs
from src.arc3_p0_top3_gate import build_records_report


ROOT = Path(__file__).resolve().parents[1]
PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "p0_top3_minimal_4p.json"
)
DEFAULT_JSON = ROOT / "research" / "ARC3_P0_TOP3_STAGE0_REPORT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_P0_TOP3_STAGE0_REPORT.md"


def build_stage0_report(
    records_by_arm: dict[str, list[Any]],
    *,
    telemetry: dict[str, Any] | None,
    panel_name: str = "stable_screen",
    bootstrap_iterations: int = 500,
    seed: int = 0,
) -> dict[str, Any]:
    full = build_records_report(
        records_by_arm,
        telemetry=telemetry,
        panel_name=panel_name,
        minimum_passes=1,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )
    comparison = full["comparison"]
    safety = comparison["safety"]
    stage0_checks = {
        **full["telemetry_checks"],
        "panel_complete": bool(safety["panel_complete"]),
        "records_valid": (
            int(safety["invalid_control_records"]) == 0
            and int(safety["invalid_treatment_records"]) == 0
        ),
        "no_level1_coverage_regression": (
            int(safety["level1_game_regressions"]) == 0
            and float(safety["level1_coverage_delta"]) >= 0
        ),
        "no_game_lost_two_levels": not bool(
            safety["any_game_lost_two_levels"]
        ),
    }
    advance = all(stage0_checks.values())
    return {
        "schema_version": 1,
        "stage": "stage0",
        "panel": panel_name,
        "passes_per_arm": 1,
        "telemetry": telemetry,
        "comparison": comparison,
        "stage0_checks": stage0_checks,
        "decision": {
            "advance_to_four_passes": advance,
            "score_gate_evaluated": False,
            "reason": (
                "This pass only checks integration, adoption, and safety. "
                "It cannot promote on one scored draw."
            ),
        },
        "claim_boundary": (
            "One-pass/arm readiness gate only. Score noise is not used as "
            "evidence of a top3 uplift."
        ),
    }


def build_from_manifest(
    manifest_path: Path,
    *,
    bootstrap_iterations: int = 500,
    seed: int = 0,
) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = {}
    for arm in ("control", "top3_on"):
        detail = (manifest.get("arms") or {}).get(arm) or {}
        run_dirs = [Path(path) for path in detail.get("run_dirs", [])]
        if len(run_dirs) != 1:
            raise ValueError(
                f"{arm} must have exactly one Stage-0 run directory"
            )
        if not run_dirs[0].is_dir():
            raise FileNotFoundError(run_dirs[0])
        records[arm] = records_from_run_dirs(run_dirs)
    return build_stage0_report(
        records,
        telemetry=manifest.get("telemetry"),
        panel_name=str(manifest.get("panel") or "stable_screen"),
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC3 P0 Top3 Stage-0 Gate",
        "",
        report["claim_boundary"],
        "",
        f"- Passes per arm: `{report['passes_per_arm']}`",
        f"- Advance to four passes: "
        f"`{report['decision']['advance_to_four_passes']}`",
        "",
        "## Checks",
        "",
    ]
    for name, ok in report["stage0_checks"].items():
        lines.append(f"- `{name}`: `{ok}`")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--bootstrap", type=int, default=500)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = build_from_manifest(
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
