"""Run the pre-registered transformed d59 pair and audit line rescue."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from audit_arc2_line_structure_selector import evaluate_panel  # noqa: E402


PANEL = Path("/root/arc2_artifacts/panels/arc2_line_d59_transform_pair")
RUN = Path("/root/arc2_artifacts/runs/arc2_line_d59_transform_pair")
REPORT = ROOT / "research" / "ARC2_LINE_TRANSFORM_PAIR_20261101.json"


def run(minutes: int) -> dict:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "src" / "run_arc2_holdout_sft_panel.py"),
            "--panel-root",
            str(PANEL),
            "--run-root",
            str(RUN),
            "--adapter",
            "/root/arc2_artifacts/models/"
            "arc2_nabidnur_holdout760_d4_steps2000_rank256",
            "--stage",
            "control",
            "--minutes",
            str(minutes),
        ],
        cwd=ROOT,
        check=False,
    )
    return {"returncode": result.returncode}


def audit() -> dict:
    result = evaluate_panel(
        input_dir=PANEL,
        inference_dir=RUN / "control_outputs",
    )
    checks = {
        "no_losses": not result["losses"],
        "attempt_1_unchanged": result["attempt_1_unchanged"],
        "both_outputs_present": result["outputs"] == 2,
        "at_least_one_transformed_gain": bool(result["gains"]),
    }
    report = {
        "schema_version": 1,
        "experiment_id": "ARC2_LINE_TRANSFORM_PAIR",
        "panel": str(PANEL),
        "result": result,
        "checks": checks,
        "decision": (
            "advance_line_structure_component"
            if all(checks.values())
            else "reject_line_structure_selector"
        ),
        "claim_boundary": (
            "Two transformed versions of one public-evaluation task. This tests "
            "the structural mechanism, not hidden score."
        ),
    }
    REPORT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--minutes", type=int, default=20)
    parser.add_argument(
        "--stage",
        choices=("run", "audit", "all"),
        default="all",
    )
    args = parser.parse_args()
    if args.stage in ("run", "all"):
        print(json.dumps(run(args.minutes), indent=2, sort_keys=True))
    if args.stage in ("audit", "all"):
        print(json.dumps(audit(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
