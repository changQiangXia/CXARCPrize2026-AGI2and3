"""Count label-free exact-rule coverage on the 240 scored-test inputs."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "research" / "public_refresh_20261101" / "trm_source_cd"
sys.path.insert(0, str(SOURCE))

from merge_agreement import exact_predictions, valid_grid  # noqa: E402


DEFAULT_OUTPUT = ROOT / "research" / "ARC2_EXACT_RULE_TEST_COVERAGE_20261101.json"
DEFAULT_SUBMISSION = ROOT / "research" / "ARC2_EXACT_RULE_TEST_SUBMISSION_20261101.json"


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--challenge",
        type=Path,
        default=ROOT / "input" / "arc-agi_test_challenges.json",
    )
    parser.add_argument("--solutions", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--submission", type=Path, default=DEFAULT_SUBMISSION)
    args = parser.parse_args()

    challenges = _load(args.challenge)
    solutions = _load(args.solutions) if args.solutions else None
    started = time.time()
    records = []
    submission: dict[str, list[dict[str, Any]]] = {}
    covered_outputs = 0
    covered_tasks = set()
    ambiguous_outputs = 0
    known_correct = []
    known_wrong = []
    for task_id, task in challenges.items():
        rows = []
        for index, test_case in enumerate(task["test"]):
            predictions = exact_predictions(task, test_case["input"])
            groups: dict[str, dict[str, Any]] = {}
            for reason, grid in predictions.items():
                if reason.startswith("near2:"):
                    # The public evidence selector admits one audited noisy
                    # transform. Keep this audit strictly demonstration-exact.
                    continue
                if not valid_grid(grid):
                    continue
                key = json.dumps(grid, separators=(",", ":"))
                group = groups.setdefault(key, {"grid": grid, "reasons": []})
                group["reasons"].append(reason)
            unique = next(iter(groups.values())) if len(groups) == 1 else None
            if unique is not None:
                covered_outputs += 1
                covered_tasks.add(task_id)
                rows.append(unique["grid"])
                if solutions is not None:
                    if np.array_equal(
                        np.asarray(unique["grid"], dtype=int),
                        np.asarray(solutions[task_id][index], dtype=int),
                    ):
                        known_correct.append(f"{task_id}_{index}")
                    else:
                        known_wrong.append(f"{task_id}_{index}")
            elif groups:
                ambiguous_outputs += 1
                rows.append(test_case["input"])
            else:
                rows.append(test_case["input"])
            records.append(
                {
                    "task_id": task_id,
                    "output_index": index,
                    "prediction_groups": len(groups),
                    "covered_unambiguous": unique is not None,
                    "reasons": unique["reasons"] if unique is not None else [],
                }
            )
        submission[task_id] = [
            {"attempt_1": grid, "attempt_2": grid} for grid in rows
        ]
    report = {
        "schema_version": 1,
        "tasks": len(challenges),
        "outputs": sum(len(task["test"]) for task in challenges.values()),
        "covered_unambiguous_outputs": covered_outputs,
        "covered_tasks": len(covered_tasks),
        "ambiguous_outputs": ambiguous_outputs,
        "elapsed_seconds": time.time() - started,
        "known_correct": known_correct,
        "known_wrong": known_wrong,
        "known_precision": (
            len(known_correct) / covered_outputs
            if solutions is not None and covered_outputs
            else None
        ),
        "records": records,
        "decision": (
            "promote_rule_fallback"
            if covered_outputs > 0
            and (solutions is None or not known_wrong)
            else "reject_rule_fallback_on_test"
        ),
        "claim_boundary": (
            "Label-free rule firing on provided test inputs. No hidden answers "
            "exist or are used."
        ),
    }
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.submission.write_text(
        json.dumps(submission, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "tasks",
                    "outputs",
                    "covered_unambiguous_outputs",
                    "covered_tasks",
                    "ambiguous_outputs",
                    "elapsed_seconds",
                    "known_precision",
                    "known_wrong",
                    "decision",
                )
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
