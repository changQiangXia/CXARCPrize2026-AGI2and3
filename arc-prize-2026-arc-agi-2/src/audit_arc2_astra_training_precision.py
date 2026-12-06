"""Measure Astra pre-gate precision on the public training task corpus."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.audit_arc2_astra_gate_pareto import _candidate


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "input"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_ASTRA_TRAINING_PRECISION_20261030.json"
)


def audit(
    input_dir: Path,
    output: Path,
    *,
    task_limit: int | None,
) -> dict[str, Any]:
    challenges = json.loads(
        (input_dir / "arc-agi_training_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    solutions = json.loads(
        (input_dir / "arc-agi_training_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    task_ids = sorted(challenges)
    if task_limit is not None:
        task_ids = task_ids[: max(0, task_limit)]
    rows = []
    reasons = Counter()
    candidates = []
    total_outputs = 0
    for task_number, task_id in enumerate(task_ids, start=1):
        task = challenges[task_id]
        for index, query in enumerate(task["test"]):
            total_outputs += 1
            grid, info = _candidate(task["train"], query["input"])
            if grid is None:
                reasons[str(info.get("reason", "unknown"))] += 1
                rows.append(
                    {
                        "task": task_id,
                        "index": index,
                        "candidate": None,
                        "reason": info.get("reason", "unknown"),
                    }
                )
                continue
            expected = np.asarray(solutions[task_id][index])
            exact = np.array_equal(np.asarray(grid), expected)
            candidates.append(
                {
                    "task": task_id,
                    "index": index,
                    "exact": bool(exact),
                    "info": info,
                    "grid": grid,
                }
            )
            rows.append(
                {
                    "task": task_id,
                    "index": index,
                    "candidate": info,
                    "exact": bool(exact),
                }
            )
        if task_number % 50 == 0:
            print(
                json.dumps(
                    {
                        "tasks": task_number,
                        "outputs": total_outputs,
                        "candidates": len(candidates),
                        "exact": sum(item["exact"] for item in candidates),
                    }
                ),
                flush=True,
            )
    exact = sum(item["exact"] for item in candidates)
    thresholds = []
    for min_best in (0, 10, 20, 30, 40, 50, 75, 100):
        for mask_factor in (0, 1, 2, 3):
            for runner_factor in (0, 2, 3, 4):
                accepted = [
                    item
                    for item in candidates
                    if item["info"]["best"] >= min_best
                    and item["info"]["best"] >= mask_factor * item["info"]["mask_area"]
                    and item["info"]["best"]
                    >= runner_factor * max(1, item["info"]["runner_up"])
                ]
                thresholds.append(
                    {
                        "min_best": min_best,
                        "mask_factor": mask_factor,
                        "runner_factor": runner_factor,
                        "accepted": len(accepted),
                        "exact": sum(item["exact"] for item in accepted),
                        "false_positive": sum(
                            not item["exact"] for item in accepted
                        ),
                    }
                )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": str(input_dir.resolve()),
        "tasks": len(task_ids),
        "outputs": total_outputs,
        "candidates": candidates,
        "abstain_reasons": dict(sorted(reasons.items())),
        "summary": {
            "candidates": len(candidates),
            "exact": exact,
            "false_positive": len(candidates) - exact,
            "precision": exact / len(candidates) if candidates else None,
        },
        "thresholds": thresholds,
        "rows": rows,
        "claim_boundary": (
            "Public training tasks only. Candidate precision is not a hidden "
            "competition score and does not establish transfer to evaluation "
            "or hidden tasks."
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
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--task-limit", type=int, default=None)
    args = parser.parse_args()
    report = audit(args.input_dir, args.output, task_limit=args.task_limit)
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
