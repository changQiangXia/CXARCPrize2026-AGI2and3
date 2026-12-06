"""Audit Astra candidates with the structural prefilter disabled."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "local_work"
)
import sys

if str(LOCAL_WORK) not in sys.path:
    sys.path.insert(0, str(LOCAL_WORK))

from candidate_solver import predict_candidates


DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_ASTRA_NOPREFILTER_TRAINING_20261030.json"
)


def audit(input_dir: Path, output: Path) -> dict[str, Any]:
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
    candidates = []
    errors = []
    total_outputs = 0
    for task_number, (task_id, task) in enumerate(sorted(challenges.items()), 1):
        for index, query in enumerate(task["test"]):
            total_outputs += 1
            try:
                predicted = predict_candidates(task["train"], query["input"])
                if len(predicted) != 1:
                    errors.append(
                        {
                            "task": task_id,
                            "index": index,
                            "reason": "multiple outputs",
                        }
                    )
                    continue
                expected = np.asarray(solutions[task_id][index])
                candidates.append(
                    {
                        "task": task_id,
                        "index": index,
                        "exact": bool(
                            np.array_equal(np.asarray(predicted[0]), expected)
                        ),
                        "grid": predicted[0],
                    }
                )
            except Exception as exc:
                errors.append(
                    {
                        "task": task_id,
                        "index": index,
                        "reason": f"{type(exc).__name__}: {exc}"[:200],
                    }
                )
        if task_number % 50 == 0:
            print(
                json.dumps(
                    {
                        "tasks": task_number,
                        "outputs": total_outputs,
                        "candidates": len(candidates),
                        "exact": sum(x["exact"] for x in candidates),
                    }
                ),
                flush=True,
            )
    exact = sum(item["exact"] for item in candidates)
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": str(input_dir.resolve()),
        "tasks": len(challenges),
        "outputs": total_outputs,
        "candidates": candidates,
        "summary": {
            "candidates": len(candidates),
            "exact": exact,
            "false_positive": len(candidates) - exact,
            "precision": exact / len(candidates) if candidates else None,
            "abstains_or_errors": len(errors),
        },
        "errors": errors,
        "claim_boundary": (
            "Public training tasks only. This shadow audit disables the "
            "structural prefilter and does not change production Astra."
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
    parser.add_argument("--input-dir", type=Path, default=ROOT / "input")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(args.input_dir, args.output)
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
