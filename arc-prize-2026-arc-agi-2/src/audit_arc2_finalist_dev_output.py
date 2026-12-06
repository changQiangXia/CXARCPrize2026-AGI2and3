"""Audit downloaded ARC2 finalist dev outputs without invoking Kaggle."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_one(root: Path, name: str) -> Path | None:
    matches = sorted(root.rglob(name))
    return matches[-1] if matches else None


def load_json(path: Path | None) -> Any:
    if path is None:
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def valid_grid(grid: Any) -> bool:
    if not isinstance(grid, list) or not 1 <= len(grid) <= 30:
        return False
    width = len(grid[0]) if isinstance(grid[0], list) else 0
    if not 1 <= width <= 30:
        return False
    return all(
        isinstance(row, list)
        and len(row) == width
        and all(
            isinstance(value, int)
            and not isinstance(value, bool)
            and 0 <= value <= 9
            for value in row
        )
        for row in grid
    )


def schema_errors(submission: Any, challenges: dict) -> list[str]:
    errors: list[str] = []
    if not isinstance(submission, dict):
        return ["submission is not an object"]
    if set(submission) != set(challenges):
        errors.append("task ids differ from local challenge set")
    for task_id, task in challenges.items():
        outputs = submission.get(task_id)
        if not isinstance(outputs, list) or len(outputs) != len(task["test"]):
            errors.append(f"{task_id}: output count mismatch")
            continue
        for index, output in enumerate(outputs):
            if not isinstance(output, dict):
                errors.append(f"{task_id}_{index}: output is not an object")
                continue
            for attempt in ("attempt_1", "attempt_2"):
                if not valid_grid(output.get(attempt)):
                    errors.append(f"{task_id}_{index}: invalid {attempt}")
    return errors


def output_exact(output: dict, expected: list) -> bool:
    return any(
        output.get(f"attempt_{attempt}") == expected
        for attempt in (1, 2)
    )


def score_tasks(
    submission: dict,
    solutions: dict,
    tasks: tuple[str, ...],
) -> dict[str, Any]:
    solved = []
    task_scores = {}
    for task_id in tasks:
        labels = solutions[task_id]
        correct = 0
        for index, expected in enumerate(labels):
            if output_exact(submission[task_id][index], expected):
                solved.append(f"{task_id}_{index}")
                correct += 1
        task_scores[task_id] = correct / len(labels)
    return {
        "task_units": sum(task_scores.values()),
        "percentage": (
            100.0 * sum(task_scores.values()) / len(tasks)
            if tasks
            else 0.0
        ),
        "solved_outputs": solved,
        "task_scores": task_scores,
    }


def compare(
    baseline: dict,
    candidate: dict,
    solutions: dict,
    tasks: tuple[str, ...],
) -> dict[str, Any]:
    changed = []
    changed_exact = []
    changed_wrong = []
    gains = []
    losses = []
    attempt1_changes = []
    for task_id in tasks:
        for index, expected in enumerate(solutions[task_id]):
            before = baseline[task_id][index]
            after = candidate[task_id][index]
            key = f"{task_id}_{index}"
            if before["attempt_1"] != after["attempt_1"]:
                attempt1_changes.append(key)
            if before != after:
                changed.append(key)
                if output_exact(after, expected):
                    changed_exact.append(key)
                else:
                    changed_wrong.append(key)
            before_exact = output_exact(before, expected)
            after_exact = output_exact(after, expected)
            if after_exact and not before_exact:
                gains.append(key)
            if before_exact and not after_exact:
                losses.append(key)
    return {
        "changed_outputs": changed,
        "changed_exact_outputs": changed_exact,
        "changed_wrong_outputs": changed_wrong,
        "attempt1_changes": attempt1_changes,
        "gains": gains,
        "losses": losses,
    }


def diagnostic_status(path: Path | None) -> Any:
    payload = load_json(path)
    if not isinstance(payload, dict):
        return None
    if "connector" in payload or "code_pack" in payload:
        return {
            name: {
                "status": value.get("status")
                if isinstance(value, dict)
                else None,
                "promotions": sum(
                    isinstance(item, dict)
                    and item.get("status") == "promoted_to_attempt_2"
                    for item in value.get("outputs", {}).values()
                )
                if isinstance(value, dict)
                else 0,
            }
            for name, value in payload.items()
            if isinstance(value, dict)
            and ("status" in value or "outputs" in value)
        }
    if "fatal_error" in payload:
        return {"fatal_error": payload["fatal_error"]}
    replaced = sum(
        isinstance(value, dict)
        and value.get("status")
        in {"attempt2_replaced", "promoted_to_attempt_2"}
        for value in payload.values()
    )
    return {
        "attempt2_replaced": replaced,
        "promoted_to_attempt_2": replaced,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("--expected-tasks", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    root = args.input_dir.resolve()
    challenges = load_json(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    )
    solutions = load_json(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    submission_path = find_one(root, "submission.json")
    baseline_path = find_one(root, "qwen_baseline_submission.json")
    if submission_path is None:
        raise FileNotFoundError(f"submission.json not found under {root}")
    if baseline_path is None:
        raise FileNotFoundError(
            f"qwen_baseline_submission.json not found under {root}"
        )

    submission = load_json(submission_path)
    baseline = load_json(baseline_path)
    pre_rule = load_json(find_one(root, "pre_rule_submission.json"))
    tasks = tuple(
        task
        for task in args.expected_tasks.split(",")
        if task
    )
    unknown = set(tasks) - set(challenges)
    if unknown:
        raise ValueError(f"unknown expected tasks: {sorted(unknown)}")

    submission_errors = schema_errors(submission, challenges)
    baseline_errors = schema_errors(baseline, challenges)
    final_score = score_tasks(submission, solutions, tasks)
    baseline_score = score_tasks(baseline, solutions, tasks)
    comparison = compare(baseline, submission, solutions, tasks)
    pre_rule_report = None
    if isinstance(pre_rule, dict) and not schema_errors(pre_rule, challenges):
        pre_rule_report = {
            "score": score_tasks(pre_rule, solutions, tasks),
            "comparison_to_baseline": compare(
                baseline,
                pre_rule,
                solutions,
                tasks,
            ),
        }

    diagnostics = {
        "astra": diagnostic_status(
            find_one(root, "astra_expert_diagnostics.json")
        ),
        "exact_rules": diagnostic_status(
            find_one(root, "exact_rule_diagnostics.json")
        ),
        "sparse_experts": diagnostic_status(
            find_one(root, "sparse_experts_diagnostics.json")
        ),
    }
    checks = {
        "submission_schema_valid": not submission_errors,
        "baseline_schema_valid": not baseline_errors,
        "attempt1_unchanged": not comparison["attempt1_changes"],
        "no_changed_wrong_outputs": not comparison["changed_wrong_outputs"],
        "no_known_losses": not comparison["losses"],
        "final_not_worse_than_baseline": (
            final_score["task_units"] >= baseline_score["task_units"]
        ),
    }
    report = {
        "input_dir": str(root),
        "expected_tasks": list(tasks),
        "files": {
            "submission": {
                "path": str(submission_path),
                "sha256": sha256(submission_path),
                "bytes": submission_path.stat().st_size,
            },
            "baseline": {
                "path": str(baseline_path),
                "sha256": sha256(baseline_path),
                "bytes": baseline_path.stat().st_size,
            },
        },
        "schema_errors": {
            "submission": submission_errors,
            "baseline": baseline_errors,
        },
        "baseline_score": baseline_score,
        "final_score": final_score,
        "comparison": comparison,
        "pre_rule": pre_rule_report,
        "diagnostics": diagnostics,
        "checks": checks,
        "valid": all(checks.values()),
    }
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    raise SystemExit(0 if report["valid"] else 1)


if __name__ == "__main__":
    main()
