"""Audit a downloaded ARC2 uncovered-tail visible-dev receipt."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "remote_outputs" / "arc2_uncovered_tail_v2"
DEFAULT_REPORT = ROOT / "research" / "ARC2_UNCOVERED_TAIL_DEV_V2_RECEIPT.json"
DEFAULT_CHALLENGES = ROOT / "input" / "arc-agi_evaluation_challenges.json"
EXPECTED_TAIL_TASK = "291dc1e1"


def load_json(path: Path) -> tuple[Any | None, str | None]:
    if not path.is_file():
        return None, f"missing file: {path}"
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except Exception as exc:
        return None, f"invalid JSON in {path}: {type(exc).__name__}: {exc}"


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


def validate_submission(
    submission: Any,
    challenges: Any,
) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not isinstance(submission, dict):
        return False, ["submission root is not an object"]
    if not isinstance(challenges, dict):
        return False, ["challenge root is not an object"]
    if set(submission) != set(challenges):
        missing = sorted(set(challenges) - set(submission))
        extra = sorted(set(submission) - set(challenges))
        errors.append(f"task key mismatch: missing={missing[:5]} extra={extra[:5]}")
    for task_id, challenge in challenges.items():
        outputs = submission.get(task_id)
        expected_count = len(challenge.get("test", []))
        if not isinstance(outputs, list) or len(outputs) != expected_count:
            errors.append(
                f"{task_id}: expected {expected_count} outputs, got "
                f"{len(outputs) if isinstance(outputs, list) else type(outputs).__name__}"
            )
            continue
        for output_index, output in enumerate(outputs):
            if not isinstance(output, dict):
                errors.append(f"{task_id}:{output_index}: output is not an object")
                continue
            for field in ("attempt_1", "attempt_2"):
                if not valid_grid(output.get(field)):
                    errors.append(f"{task_id}:{output_index}: invalid {field}")
    return not errors, errors


def run_checks(
    output_dir: Path,
    challenges_path: Path,
    expected_tail_task: str,
) -> dict[str, Any]:
    checks: dict[str, bool] = {}
    errors: list[str] = []
    details: dict[str, Any] = {}

    status, error = load_json(output_dir / "arc2_uncovered_tail_status.json")
    checks["tail_status_present"] = status is not None
    if error:
        errors.append(error)
    if isinstance(status, dict):
        task_list = status.get("tasks")
        details["tail_status"] = status
        checks["tail_enabled"] = status.get("enabled") is True
        checks["tail_task_expected"] = (
            isinstance(task_list, list) and expected_tail_task in task_list
        )
        checks["tail_returncode_zero"] = status.get("returncode") == 0
        checks["tail_no_reason"] = not bool(status.get("reason"))
        for name in (
            "tail_enabled",
            "tail_task_expected",
            "tail_returncode_zero",
            "tail_no_reason",
        ):
            if not checks[name]:
                errors.append(f"tail status check failed: {name}")
    else:
        checks["tail_enabled"] = False
        checks["tail_task_expected"] = False
        checks["tail_returncode_zero"] = False
        checks["tail_no_reason"] = False

    tasks, error = load_json(output_dir / "arc2_uncovered_tail_tasks.json")
    checks["tail_tasks_file_present"] = tasks is not None
    if error:
        errors.append(error)
    checks["tail_tasks_exact"] = tasks == [expected_tail_task]
    if not checks["tail_tasks_exact"]:
        errors.append(
            f"tail task file expected [{expected_tail_task!r}], got {tasks!r}"
        )

    inference_dir = output_dir / "inference_outputs"
    checks["inference_dir_present"] = inference_dir.is_dir()
    if inference_dir.is_dir():
        tail_candidates = sorted(
            path.name
            for path in inference_dir.iterdir()
            if path.is_file()
            and path.name.startswith(f"{expected_tail_task}_")
            and ".p3" in path.name
        )
        primary_candidates = sorted(
            path.name
            for path in inference_dir.iterdir()
            if path.is_file() and ".p3" not in path.name
        )
    else:
        tail_candidates = []
        primary_candidates = []
        errors.append(f"missing directory: {inference_dir}")
    checks["tail_candidate_present"] = bool(tail_candidates)
    checks["primary_candidate_present"] = bool(primary_candidates)
    details["tail_candidate_files"] = tail_candidates
    details["primary_candidate_count"] = len(primary_candidates)
    if not checks["tail_candidate_present"]:
        errors.append(f"no .p3 candidate for {expected_tail_task}")
    if not checks["primary_candidate_present"]:
        errors.append("no primary candidate files")

    submission, error = load_json(output_dir / "submission.json")
    checks["submission_present"] = submission is not None
    if error:
        errors.append(error)
    challenges, error = load_json(challenges_path)
    checks["challenges_present"] = challenges is not None
    if error:
        errors.append(error)
    if submission is not None and challenges is not None:
        submission_ok, submission_errors = validate_submission(
            submission,
            challenges,
        )
        checks["submission_schema_valid"] = submission_ok
        errors.extend(submission_errors)
        details["submission_task_count"] = (
            len(submission) if isinstance(submission, dict) else None
        )
    else:
        checks["submission_schema_valid"] = False

    baseline, error = load_json(output_dir / "qwen_baseline_submission.json")
    checks["qwen_baseline_present"] = baseline is not None
    if error:
        errors.append(error)
    diagnostics, error = load_json(output_dir / "astra_expert_diagnostics.json")
    checks["astra_diagnostics_present"] = diagnostics is not None
    if error:
        errors.append(error)

    log_paths = sorted(output_dir.glob("*.log"))
    checks["kernel_log_present"] = bool(log_paths)
    if log_paths:
        log_text = "\n".join(
            path.read_text(encoding="utf-8", errors="replace")
            for path in log_paths
        )
        checks["kernel_log_no_traceback"] = "Traceback" not in log_text
        checks["kernel_log_model_resolved"] = (
            "No config file found" not in log_text
        )
        if not checks["kernel_log_no_traceback"]:
            errors.append("kernel log contains Traceback")
        if not checks["kernel_log_model_resolved"]:
            errors.append("kernel log contains Unsloth no-config failure")
    else:
        checks["kernel_log_no_traceback"] = False
        checks["kernel_log_model_resolved"] = False
        errors.append("kernel log missing")

    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "output_dir": str(output_dir),
        "expected_tail_task": expected_tail_task,
        "checks": checks,
        "details": details,
        "errors": errors,
        "ok": all(checks.values()) and not errors,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--challenges", type=Path, default=DEFAULT_CHALLENGES)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--expected-tail-task", default=EXPECTED_TAIL_TASK)
    args = parser.parse_args()
    report = run_checks(
        args.output_dir.resolve(),
        args.challenges.resolve(),
        args.expected_tail_task,
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
