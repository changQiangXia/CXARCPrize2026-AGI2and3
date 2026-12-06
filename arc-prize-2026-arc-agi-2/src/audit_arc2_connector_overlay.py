"""Replay the connector attempt-2 override on a frozen submission."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from src.arc2_code_pack_expert import expert_guess as code_pack_guess
from src.arc2_connector_assembly_expert import expert_guess


def score(submission: dict, challenges: dict, solutions: dict) -> float:
    total = 0.0
    for task_id, task in challenges.items():
        task_score = 0.0
        for index, expected in enumerate(solutions[task_id]):
            row = submission[task_id][index]
            if row["attempt_1"] == expected or row["attempt_2"] == expected:
                task_score += 1
        total += task_score / len(solutions[task_id])
    return 100.0 * total / len(challenges)


def audit(
    baseline_submission: dict,
    challenges: dict,
    solutions: dict,
) -> tuple[dict, dict]:
    before = copy.deepcopy(baseline_submission)
    after = copy.deepcopy(baseline_submission)
    replacements = []
    diagnostics = {"connector": {}, "code_pack": {}}
    experts = (
        ("connector", expert_guess),
        ("code_pack", code_pack_guess),
    )
    for expert_name, expert in experts:
        for task_id, task in challenges.items():
            for index, test_case in enumerate(task["test"]):
                entry = after[task_id][index]
                grid, info = expert(task["train"], test_case["input"])
                key = f"{task_id}:{index}"
                diagnostics[expert_name][key] = info
                if grid is None or grid == entry["attempt_1"]:
                    continue
                if grid == entry["attempt_2"]:
                    continue
                before_correct = (
                    entry["attempt_2"] == solutions[task_id][index]
                )
                entry["attempt_2"] = copy.deepcopy(grid)
                replacements.append(
                    {
                        "output": key,
                        "expert": expert_name,
                        "old_attempt_2_correct": before_correct,
                        "new_attempt_2_correct": (
                            grid == solutions[task_id][index]
                        ),
                    }
                )
    for task_id in before:
        for old, new in zip(before[task_id], after[task_id]):
            if old["attempt_1"] != new["attempt_1"]:
                raise AssertionError(
                    f"attempt_1 changed for {task_id}"
                )
    report = {
        "before_score": score(before, challenges, solutions),
        "after_score": score(after, challenges, solutions),
        "replacements": replacements,
        "replacement_count": len(replacements),
        "gained_outputs": sum(
            row["new_attempt_2_correct"]
            and not row["old_attempt_2_correct"]
            for row in replacements
        ),
        "lost_outputs": sum(
            row["old_attempt_2_correct"]
            and not row["new_attempt_2_correct"]
            for row in replacements
        ),
        "diagnostics": diagnostics,
    }
    report["delta_points"] = (
        report["after_score"] - report["before_score"]
    )
    return after, report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline-submission", type=Path, required=True)
    parser.add_argument("--challenges", type=Path, required=True)
    parser.add_argument("--solutions", type=Path, required=True)
    parser.add_argument("--output-submission", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    baseline = json.loads(
        args.baseline_submission.read_text(encoding="utf-8")
    )
    challenges = json.loads(args.challenges.read_text(encoding="utf-8"))
    solutions = json.loads(args.solutions.read_text(encoding="utf-8"))
    submission, report = audit(baseline, challenges, solutions)
    args.output_submission.write_text(
        json.dumps(submission),
        encoding="utf-8",
    )
    args.report.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
