"""Validate the local Koushik v1 + Astra one-task reproduction artifacts."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "local_work"
)
DEFAULT_INPUT = ROOT / "input"
DEFAULT_OUTPUT = ROOT / "research" / "ARC2_KOUSHI_V1_LOCAL_DEV4_AUDIT.json"
TASK_IDS = ("0934a4d8", "36a08778", "981571dc", "aa4ec2a5")


def _valid_grid(grid: Any) -> bool:
    if not isinstance(grid, list) or not grid or not isinstance(grid[0], list):
        return False
    width = len(grid[0])
    return (
        1 <= len(grid) <= 30
        and 1 <= width <= 30
        and all(
            len(row) == width
            and all(
                isinstance(value, int)
                and not isinstance(value, bool)
                and 0 <= value <= 9
                for value in row
            )
            for row in grid
        )
    )


def _score(
    submission: dict[str, Any],
    solutions: dict[str, Any],
) -> dict[str, Any]:
    task_units = 0.0
    solved_outputs = []
    task_scores = {}
    for task_id, expected_outputs in solutions.items():
        task_score = 0.0
        for index, expected in enumerate(expected_outputs):
            output = submission[task_id][index]
            if any(
                np.array_equal(np.asarray(output[attempt]), np.asarray(expected))
                for attempt in ("attempt_1", "attempt_2")
            ):
                weight = 1.0 / len(expected_outputs)
                task_units += weight
                task_score += weight
                solved_outputs.append(f"{task_id}_{index}")
        task_scores[task_id] = task_score
    return {
        "task_units": task_units,
        "percentage": 100.0 * task_units / len(solutions),
        "solved_outputs": sorted(solved_outputs),
        "solved_tasks": sum(score >= 1.0 for score in task_scores.values()),
        "partially_solved_tasks": sum(
            0.0 < score < 1.0 for score in task_scores.values()
        ),
        "task_scores": task_scores,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    work_dir = args.work_dir.resolve()
    input_dir = args.input_dir.resolve()
    challenges = json.loads(
        (input_dir / "arc-agi_evaluation_challenges.json").read_text()
    )
    solutions = json.loads(
        (input_dir / "arc-agi_evaluation_solutions.json").read_text()
    )
    submission = json.loads((work_dir / "submission.json").read_text())
    baseline = json.loads(
        (work_dir / "qwen_baseline_submission.json").read_text()
    )
    diagnostics = json.loads(
        (work_dir / "astra_expert_diagnostics.json").read_text()
    )
    promoted = sorted(
        key
        for key, info in diagnostics.items()
        if info.get("status") == "promoted_to_attempt_2"
    )
    before = _score(baseline, solutions)
    after = _score(submission, solutions)
    gained = sorted(set(after["solved_outputs"]) - set(before["solved_outputs"]))
    lost = sorted(set(before["solved_outputs"]) - set(after["solved_outputs"]))
    checks = {
        "task_set_exact": set(submission) == set(challenges),
        "baseline_task_set_exact": set(baseline) == set(challenges),
        "output_counts_exact": all(
            len(submission[task_id]) == len(challenges[task_id]["test"])
            for task_id in challenges
        ),
        "attempt1_unchanged": all(
            submission[task_id][index]["attempt_1"]
            == baseline[task_id][index]["attempt_1"]
            for task_id in challenges
            for index in range(len(challenges[task_id]["test"]))
        ),
        "all_grids_valid": all(
            _valid_grid(entry[attempt])
            for output in submission.values()
            for entry in output
            for attempt in ("attempt_1", "attempt_2")
        ),
        "expert_promoted_0934a4d8": "0934a4d8:0" in promoted,
        "no_outputs_lost": not lost,
        "nonnegative_delta": after["task_units"] >= before["task_units"],
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "work_dir": str(work_dir),
        "task": "dev_default_4",
        "before": {key: value for key, value in before.items() if key != "task_scores"},
        "after": {key: value for key, value in after.items() if key != "task_scores"},
        "per_task": {
            task_id: {
                "before_task_score": before["task_scores"][task_id],
                "after_task_score": after["task_scores"][task_id],
                "delta": (
                    after["task_scores"][task_id]
                    - before["task_scores"][task_id]
                ),
            }
            for task_id in TASK_IDS
        },
        "delta_task_units": after["task_units"] - before["task_units"],
        "delta_points": after["percentage"] - before["percentage"],
        "promoted": promoted,
        "gained": gained,
        "lost": lost,
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Four-task matched public-evaluation dev panel. This validates "
            "mechanism and integration, not hidden-score transfer."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
