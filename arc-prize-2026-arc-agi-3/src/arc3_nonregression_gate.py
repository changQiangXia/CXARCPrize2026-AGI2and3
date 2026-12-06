"""Evaluate score non-inferiority against an exact ARC3 v3 control."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from src.arc3_lab.experiments import RunRecord, records_from_run_dirs
from src.arc3_lab.panels import Panel, PanelRegistry
from src.arc3_minimal_arm_gate import evaluate_comparison


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_NONREGRESSION_GATE_REPORT.json"


def evaluate_nonregression(
    control: list[RunRecord],
    treatment: list[RunRecord],
    panel: Panel,
    *,
    minimum_passes: int = 8,
    margin_rhae: float = 0.5,
    bootstrap_iterations: int = 5000,
    seed: int = 0,
) -> dict[str, Any]:
    """Return a strict score/safety non-inferiority decision."""

    if margin_rhae < 0:
        raise ValueError("margin_rhae must be non-negative")
    comparison = evaluate_comparison(
        control,
        treatment,
        panel,
        minimum_passes=minimum_passes,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )
    safety = comparison["safety"]
    lower = float(comparison["delta_ci95"][0])
    checks = {
        "minimum_passes_met": bool(safety["minimum_passes_met"]),
        "panel_complete": bool(safety["panel_complete"]),
        "records_valid": (
            int(safety["invalid_control_records"]) == 0
            and int(safety["invalid_treatment_records"]) == 0
        ),
        "level1_coverage_not_regressed": (
            int(safety["level1_game_regressions"]) == 0
            and float(safety["level1_coverage_delta"]) >= 0
        ),
        "no_game_lost_two_levels": not bool(
            safety["any_game_lost_two_levels"]
        ),
        "rhae_confidence_lower_within_margin": lower >= -margin_rhae,
    }
    noninferior = all(checks.values())
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "panel": panel.name,
        "minimum_passes": minimum_passes,
        "margin_rhae": margin_rhae,
        "comparison": comparison,
        "checks": checks,
        "failed": [name for name, ok in checks.items() if not ok],
        "noninferiority_passed": noninferior,
        "superiority_observed": (
            float(comparison["delta_ci95"][0]) > 0
            and bool(safety["safe"])
        ),
        "claim_boundary": (
            "Panel-specific non-inferiority only. This does not guarantee "
            "no degradation on hidden games."
        ),
    }


def build_from_manifest(
    manifest_path: Path,
    *,
    bootstrap_iterations: int = 5000,
    seed: int = 0,
) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    panel_name = str(manifest.get("panel") or "")
    panel = PanelRegistry.load().get(panel_name)
    minimum_passes = int(manifest.get("minimum_passes") or 8)
    margin_rhae = float(manifest.get("margin_rhae", 0.5))
    records: dict[str, list[RunRecord]] = {}
    for arm in ("control", "treatment"):
        detail = (manifest.get("arms") or {}).get(arm) or {}
        run_dirs = [Path(path) for path in detail.get("run_dirs", [])]
        if len(run_dirs) < minimum_passes:
            raise ValueError(
                f"{arm} has {len(run_dirs)} run directories; "
                f"expected at least {minimum_passes}"
            )
        missing = [str(path) for path in run_dirs if not path.is_dir()]
        if missing:
            raise FileNotFoundError(f"missing {arm} run directories: {missing}")
        records[arm] = records_from_run_dirs(run_dirs[:minimum_passes])
    return evaluate_nonregression(
        records["control"],
        records["treatment"],
        panel,
        minimum_passes=minimum_passes,
        margin_rhae=margin_rhae,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--bootstrap", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = build_from_manifest(
        args.manifest,
        bootstrap_iterations=args.bootstrap,
        seed=args.seed,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "checks": report["checks"],
        "noninferiority_passed": report["noninferiority_passed"],
        "superiority_observed": report["superiority_observed"],
    }, indent=2))
    raise SystemExit(0 if report["noninferiority_passed"] else 1)


if __name__ == "__main__":
    main()
