"""Combine local artifacts into a single ARC-AGI-2 dev-release gate."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--readiness", type=Path, required=True)
    parser.add_argument("--provenance", type=Path, required=True)
    parser.add_argument("--smoke", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    selection = load(args.selection)
    readiness = load(args.readiness)
    provenance = load(args.provenance)
    smoke = load(args.smoke)
    selected = selection.get("selected", {})
    primary = selection.get("primary", {})
    coverage = selection.get("candidate_coverage", {})
    checks = {
        "readiness_passed": readiness.get("ready_for_dev_request") is True,
        "selection_has_120_tasks": selection.get("task_count") == 120,
        "selection_has_final_percentage": isinstance(
            selected.get("percentage"),
            (int, float),
        ),
        "selection_not_below_primary": (
            selected.get("task_units", float("-inf"))
            >= primary.get("task_units", float("inf"))
        ),
        "selection_has_no_primary_losses": not selection.get(
            "outputs_lost_vs_primary",
            [],
        ),
        "fallback_fraction_at_most_20_percent": (
            coverage.get("fallback_outputs", 0)
            <= 0.2 * selection.get("test_output_count", 0)
        ),
        "provenance_passed": provenance.get("passed") is True,
        "no_pass_a_timeouts": not provenance.get("timed_out_tasks", []),
        "hidden_schema_matches_sample": (
            smoke.get("schema_complete") is True
            and smoke.get("task_ids_match_sample") is True
            and smoke.get("output_counts_match_sample") is True
        ),
    }
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "selection": {
            "primary_percentage": primary.get("percentage"),
            "selected_percentage": selected.get("percentage"),
            "delta_task_units": selection.get(
                "delta_task_units_vs_primary"
            ),
            "fallback_outputs": coverage.get("fallback_outputs"),
        },
        "checks": checks,
        "release_ready": all(checks.values()),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(checks, indent=2))
    print("release_ready:", report["release_ready"])
    print("wrote", args.output)
    if not report["release_ready"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
