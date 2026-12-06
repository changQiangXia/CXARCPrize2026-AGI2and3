"""Fail-closed audit of downloaded ARC2 code-competition dev outputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TASKS = ("0934a4d8", "36a08778", "981571dc", "aa4ec2a5")
KNOWN_DEV_CORRECT_OUTPUTS = {
    "36a08778_0",
    "36a08778_1",
    "981571dc_0",
    "aa4ec2a5_0",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def valid_grid(grid: object) -> bool:
    if not isinstance(grid, list) or not 1 <= len(grid) <= 30:
        return False
    width = None
    for row in grid:
        if not isinstance(row, list) or not 1 <= len(row) <= 30:
            return False
        if width is None:
            width = len(row)
        elif len(row) != width:
            return False
        if any(
            isinstance(value, bool)
            or not isinstance(value, int)
            or not 0 <= value <= 9
            for value in row
        ):
            return False
    return True


def expected_output_keys(challenges: dict) -> list[str]:
    return [
        f"{task_id}_{index}"
        for task_id, task in challenges.items()
        for index in range(len(task["test"]))
    ]


def score_submission(challenges: dict, solutions: dict, submission: dict) -> dict:
    task_scores = {}
    solved_outputs = []
    for task_id, task in challenges.items():
        outputs = task["test"]
        correct = 0
        for index, expected in enumerate(solutions[task_id]):
            output = submission[task_id][index]
            if any(output.get(f"attempt_{n}") == expected for n in (1, 2)):
                correct += 1
                solved_outputs.append(f"{task_id}_{index}")
        task_scores[task_id] = correct / len(outputs)
    task_units = sum(task_scores.values())
    return {
        "task_units": task_units,
        "percentage": 100.0 * task_units / len(challenges),
        "solved_tasks": sum(score == 1.0 for score in task_scores.values()),
        "partially_solved_tasks": sum(
            0 < score < 1.0 for score in task_scores.values()
        ),
        "solved_outputs": solved_outputs,
        "task_scores": task_scores,
    }


def audit(input_dir: Path, expected_tasks: tuple[str, ...]) -> dict:
    submission_path = input_dir / "submission.json"
    manifest_path = input_dir / "selection_manifest.json"
    log_paths = sorted(input_dir.glob("*.log"))
    missing = [
        str(path)
        for path in (submission_path, manifest_path, *log_paths)
        if not path.is_file()
    ]
    if len(log_paths) != 1:
        raise ValueError(f"expected one kernel log, found {len(log_paths)}")
    if missing:
        raise FileNotFoundError(f"missing required dev outputs: {missing}")

    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text()
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    submission = json.loads(submission_path.read_text())
    manifest = json.loads(manifest_path.read_text())
    log_entries = json.loads(log_paths[0].read_text())
    if not isinstance(log_entries, list):
        raise ValueError("kernel log is not a JSON event list")
    log_text = "\n".join(str(entry.get("data", "")) for entry in log_entries)

    expected_keys = expected_output_keys(challenges)
    selected_keys = manifest.get("selected_outputs", [])
    fallback_keys = manifest.get("fallback_outputs", [])
    selected_set = set(selected_keys)
    fallback_set = set(fallback_keys)
    expected_set = set(expected_keys)
    selected_tasks = {key.rsplit("_", 1)[0] for key in selected_keys}
    expected_task_set = set(expected_tasks)

    submission_shape_errors = []
    if set(submission) != set(challenges):
        submission_shape_errors.append("submission task ids do not match challenges")
    for task_id, task in challenges.items():
        outputs = submission.get(task_id)
        expected_count = len(task["test"])
        if not isinstance(outputs, list) or len(outputs) != expected_count:
            submission_shape_errors.append(
                f"{task_id}: expected {expected_count} outputs"
            )
            continue
        for index, output in enumerate(outputs):
            if not isinstance(output, dict):
                submission_shape_errors.append(
                    f"{task_id}_{index}: output is not an object"
                )
                continue
            for attempt in ("attempt_1", "attempt_2"):
                if not valid_grid(output.get(attempt)):
                    submission_shape_errors.append(
                        f"{task_id}_{index}: invalid {attempt}"
                    )

    trained_tasks = sorted(
        set(re.findall(r"\[Rank \d+\] trained ([A-Za-z0-9]+) ", log_text))
    )
    fatal_lines = [
        line[:500]
        for line in log_text.splitlines()
        if re.search(
            r"\bFATAL\b|\bERROR on\b|Traceback \(most recent call last\)",
            line,
        )
    ]
    checks = {
        "kernel_log_is_json": True,
        "four_task_probe_declared": (
            f"[starter] {len(expected_tasks)} tasks," in log_text
        ),
        "dev_loop_finished": (
            "[starter] finished:" in log_text
            and (
                f"main queue reached 0/{len(expected_tasks)}" in log_text
                or f"main queue reached {len(expected_tasks)}/"
                f"{len(expected_tasks)}" in log_text
            )
        ),
        "starter_exit_code_zero": "starter exit code: 0 " in log_text
        or "starter exit code: 0 |" in log_text,
        "no_selection_failure": "selection failed" not in log_text,
        "no_benchmark_failure": "benchmark failed" not in log_text,
        "at_least_one_task_trained": bool(trained_tasks),
        "all_expected_tasks_trained": set(trained_tasks) == expected_task_set,
        "no_worker_fatal_or_traceback": not fatal_lines,
        "manifest_commit_tasks_exact": set(
            manifest.get("commit_tasks", [])
        )
        == expected_task_set,
        "manifest_has_adaptive_candidates": (
            int(manifest.get("selected_output_count", 0)) > 0
            and bool(selected_keys)
        ),
        "selected_tasks_are_committed_tasks": bool(selected_tasks)
        and selected_tasks <= expected_task_set,
        "selected_keys_cover_manifest_count": (
            len(selected_keys) == manifest.get("selected_output_count")
        ),
        "selected_and_fallback_partition_expected_outputs": (
            not selected_set & fallback_set
            and selected_set | fallback_set == expected_set
            and len(selected_keys) == len(selected_set)
            and len(fallback_keys) == len(fallback_set)
        ),
        "submission_has_120_tasks_and_172_outputs": (
            len(submission) == 120
            and sum(len(outputs) for outputs in submission.values())
            == len(expected_keys)
            == 172
        ),
        "all_attempts_are_valid_nonempty_grids": not submission_shape_errors,
    }
    scored = score_submission(challenges, solutions, submission)
    selected_outputs = set(selected_keys)
    selected_correct = [
        key for key in scored["solved_outputs"] if key in selected_outputs
    ]
    fallback_correct = [
        key for key in scored["solved_outputs"] if key in fallback_set
    ]
    checks["dev_replay_score_positive"] = scored["task_units"] > 0
    checks["selected_candidates_include_correct_output"] = bool(
        selected_correct
    )
    checks["known_dev_correct_outputs_reproduced"] = (
        KNOWN_DEV_CORRECT_OUTPUTS <= set(selected_correct)
    )
    checks["dev_replay_has_expected_three_task_units"] = (
        scored["task_units"] >= 3.0
    )
    checks["no_failed_checks"] = all(checks.values())
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input_dir": str(input_dir.resolve()),
        "expected_tasks": sorted(expected_tasks),
        "files": {
            path.name: {
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
            for path in (submission_path, manifest_path, log_paths[0])
        },
        "runtime": {
            "trained_tasks": trained_tasks,
            "selected_output_count": manifest.get("selected_output_count"),
            "fallback_output_count": manifest.get("fallback_outputs").__len__(),
            "selected_keys": selected_keys,
            "fatal_lines": fatal_lines,
        },
        "submission": {
            "task_count": len(submission),
            "output_count": len(expected_keys),
            "shape_errors": submission_shape_errors,
        },
        "local_replay_score": scored,
        "selected_correct_outputs": selected_correct,
        "fallback_correct_outputs": fallback_correct,
        "checks": checks,
        "valid": checks["no_failed_checks"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_dir", type=Path)
    parser.add_argument(
        "--expected-tasks",
        default=",".join(DEFAULT_TASKS),
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit(
        args.input_dir,
        tuple(filter(None, args.expected_tasks.split(","))),
    )
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    raise SystemExit(0 if report["valid"] else 1)


if __name__ == "__main__":
    main()
