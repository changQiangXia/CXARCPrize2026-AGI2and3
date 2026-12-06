"""Compare stable-seed Koushik+Astra against the frozen local control."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.validate_arc2_koushik_v1_local_output import (  # noqa: F401
    TASK_IDS,
    _score,
    _valid_grid,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "local_work"
)
DEFAULT_WORK = ROOT / "research" / "arc2_koushik_v1_stable_seed_local"
DEFAULT_INPUT = ROOT / "input"
DEFAULT_OUTPUT = ROOT / "research" / "ARC2_KOUSHI_V1_STABLE_SEED_AUDIT.json"


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def audit(
    *,
    work_dir: Path = DEFAULT_WORK,
    control_work: Path = CONTROL_WORK,
    input_dir: Path = DEFAULT_INPUT,
    output: Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    solutions = _read_json(input_dir / "arc-agi_evaluation_solutions.json")
    panel_solutions = {task: solutions[task] for task in TASK_IDS}
    control = _read_json(control_work / "submission.json")
    treatment = _read_json(work_dir / "submission.json")
    diagnostics = _read_json(work_dir / "astra_expert_diagnostics.json")
    before = _score(control, panel_solutions)
    after = _score(treatment, panel_solutions)
    gained = sorted(
        set(after["solved_outputs"]) - set(before["solved_outputs"])
    )
    lost = sorted(
        set(before["solved_outputs"]) - set(after["solved_outputs"])
    )
    checks = {
        "control_task_set_exact": set(control) == set(solutions),
        "treatment_task_set_exact": set(treatment) == set(solutions),
        "output_counts_exact": all(
            len(treatment[task]) == len(solutions[task])
            for task in TASK_IDS
        ),
        "attempt1_unchanged": all(
            control[task][index]["attempt_1"]
            == treatment[task][index]["attempt_1"]
            for task in TASK_IDS
            for index in range(len(solutions[task]))
        ),
        "all_grids_valid": all(
            _valid_grid(entry[attempt])
            for task in TASK_IDS
            for entry in treatment[task]
            for attempt in ("attempt_1", "attempt_2")
        ),
        "astra_promotion_present": any(
            value.get("status") == "promoted_to_attempt_2"
            for value in diagnostics.values()
            if isinstance(value, dict)
        ),
        "no_output_losses": not lost,
        "nonnegative_delta": after["task_units"] >= before["task_units"],
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "experiment_id": "ARC2_STABLE_SCORING_SEED",
        "control_work": str(control_work),
        "treatment_work": str(work_dir),
        "before": {
            key: value
            for key, value in before.items()
            if key != "task_scores"
        },
        "after": {
            key: value
            for key, value in after.items()
            if key != "task_scores"
        },
        "delta_task_units": after["task_units"] - before["task_units"],
        "delta_points": after["percentage"] - before["percentage"],
        "gained": gained,
        "lost": lost,
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "advance_stable_seed"
            if all(checks.values())
            else "reject_stable_seed"
        ),
        "claim_boundary": (
            "Matched four-task public-evaluation panel only. Passing does not "
            "establish hidden-score improvement or authorize a remote push."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--control-work", type=Path, default=CONTROL_WORK)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(
        work_dir=args.work_dir.resolve(),
        control_work=args.control_work.resolve(),
        input_dir=args.input_dir.resolve(),
        output=args.output.resolve(),
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
