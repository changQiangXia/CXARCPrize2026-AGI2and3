"""Replay the three-task cross-expert A/B panel through the finalizer."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from src.audit_arc2_p4_structural_selector import _load_pool_dirs
from src.audit_arc2_structural_cross_experts import _panel


ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "research" / "arc2_evgen_cross_experts_key3_ab_20261102"
PASS_A = RUN / "treatment_outputs_pass_a"
PASS_B = RUN / "treatment_outputs_pass_b"
OUTPUT = (
    ROOT / "research" / "ARC2_EVGEN_CROSS_EXPERTS_KEY3_REPLAY_20261102.json"
)
TASKS = ("3dc255db", "4c7dc4dd", "b5ca7ac4")


def replay() -> dict:
    if not PASS_A.is_dir() or not PASS_B.is_dir():
        raise FileNotFoundError("both A and B output directories are required")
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
    pool = _load_pool_dirs(
        [
            (PASS_A, ""),
            (PASS_B, ".second"),
        ]
    )
    files_a = len(
        [path for path in PASS_A.iterdir() if path.is_file()]
    )
    files_b = len(
        [path for path in PASS_B.iterdir() if path.is_file()]
    )
    run_summary_path = RUN / "run_summary.json"
    run_summary = (
        json.loads(run_summary_path.read_text(encoding="utf-8"))
        if run_summary_path.is_file()
        else None
    )
    result = _panel(
        "evgen_cross_experts_key3_ab",
        pool,
        challenges,
        solutions,
    )
    checks = {
        **result["checks"],
        "pass_a_files_present": files_a > 0,
        "pass_b_files_present": files_b > 0,
        "all_tasks_present": all(
            f"{task_id}_{index}" in pool
            for task_id in TASKS
            for index in range(len(challenges[task_id]["test"]))
        ),
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_EVGEN_CROSS_EXPERTS_KEY3_REPLAY",
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "tasks": list(TASKS),
        "pass_a_file_count": files_a,
        "pass_b_file_count": files_b,
        "runner_summary": run_summary,
        "result": result,
        "all_tasks_solved": (
            result["scores"]["final"] == len(TASKS)
        ),
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Three-task one-GPU Evgen A/B replay. It validates real "
            "candidate-pool transfer for the new mechanisms, not the "
            "four-L4 scheduler or hidden score."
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
