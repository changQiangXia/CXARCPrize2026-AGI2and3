"""Replay cross experts on a completed Evgen A/B smoke panel."""

from __future__ import annotations

import json
from pathlib import Path

from src.audit_arc2_p4_structural_selector import _load_pool_dirs
from src.audit_arc2_structural_cross_experts import _panel


ROOT = Path(__file__).resolve().parents[1]
SMOKE = ROOT / "research" / "arc2_evgen_structural_smoke_ab2"
OUTPUT = (
    ROOT / "research" / "ARC2_EVGEN_CROSS_EXPERTS_SMOKE_AB2_20261102.json"
)
TASKS = ("c7f57c3e", "800d221b")


def replay() -> dict:
    challenges = json.loads(
        (
            ROOT / "input" / "arc-agi_evaluation_challenges.json"
        ).read_text(encoding="utf-8")
    )
    solutions = json.loads(
        (
            ROOT / "input" / "arc-agi_evaluation_solutions.json"
        ).read_text(encoding="utf-8")
    )
    challenges = {
        task_id: challenges[task_id] for task_id in TASKS
    }
    solutions = {
        task_id: solutions[task_id] for task_id in TASKS
    }
    pass_a = SMOKE / "treatment_outputs_pass_a"
    pass_b = SMOKE / "treatment_outputs_pass_b"
    pool = _load_pool_dirs(
        [
            (pass_a, ""),
            (pass_b, ".second"),
        ]
    )
    result = _panel(
        "evgen_structural_smoke_ab2",
        pool,
        challenges,
        solutions,
    )
    checks = {
        **result["checks"],
        "pass_a_files_present": (
            len([path for path in pass_a.iterdir() if path.is_file()])
            > 0
        ),
        "pass_b_files_present": (
            len([path for path in pass_b.iterdir() if path.is_file()])
            > 0
        ),
        "both_tasks_solved": (
            result["scores"]["final"] == len(TASKS)
        ),
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_EVGEN_CROSS_EXPERTS_SMOKE_AB2",
        "recorded_at_utc": "2026-11-02T13:32:00Z",
        "tasks": list(TASKS),
        "pass_a_file_count": len(
            [path for path in pass_a.iterdir() if path.is_file()]
        ),
        "pass_b_file_count": len(
            [path for path in pass_b.iterdir() if path.is_file()]
        ),
        "result": result,
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Two-task replay over an already completed one-GPU Evgen A/B "
            "smoke. It verifies finalizer integration, not the 120-task "
            "four-L4 pool or hidden score."
        ),
    }


def main() -> None:
    report = replay()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
