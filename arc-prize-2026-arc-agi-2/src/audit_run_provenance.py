"""Check that local TTT outputs belong to the requested run window."""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path


def run_epoch_from_log(log_path: Path) -> float:
    match = re.search(r"FULL_EVAL_(\d{8}T\d{6}Z)", log_path.name)
    if not match:
        raise ValueError(
            "run log filename has no FULL_EVAL_<UTC timestamp> component"
        )
    return datetime.strptime(
        match.group(1),
        "%Y%m%dT%H%M%SZ",
    ).replace(tzinfo=timezone.utc).timestamp()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inference-dir", type=Path, required=True)
    parser.add_argument("--run-log", type=Path, required=True)
    parser.add_argument("--telemetry", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    challenges = json.loads(
        (
            Path(__file__).resolve().parents[1]
            / "input"
            / "arc-agi_evaluation_challenges.json"
        ).read_text()
    )
    start_epoch = run_epoch_from_log(args.run_log)
    files = [
        path
        for path in args.inference_dir.iterdir()
        if path.is_file()
    ]
    task_files = {}
    stale_files = []
    for path in files:
        task_id = path.name.split("_", 1)[0]
        task_files.setdefault(task_id, []).append(path)
        if path.stat().st_mtime < start_epoch:
            stale_files.append(path.name)

    records = []
    if args.telemetry.is_file():
        for line in args.telemetry.read_text().splitlines():
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    pass_counts = {
        pass_name: sum(
            record.get("pass_name") == pass_name
            for record in records
        )
        for pass_name in ("A", "B")
    }
    telemetry_tasks = {
        str(record.get("task"))
        for record in records
        if record.get("pass_name") == "A"
        and not record.get("timed_out", False)
    }
    timed_out_tasks = {
        str(record.get("task"))
        for record in records
        if record.get("pass_name") == "A"
        and record.get("timed_out", False)
    } & set(challenges)
    accounted_tasks = (set(task_files) | telemetry_tasks) & set(challenges)
    report = {
        "run_log": str(args.run_log),
        "run_start_epoch_utc": datetime.fromtimestamp(
            start_epoch,
            timezone.utc,
        ).isoformat(),
        "expected_tasks": len(challenges),
        "tasks_with_result_files": len(
            set(task_files) & set(challenges)
        ),
        "result_files": len(files),
        "tasks_without_result_files": sorted(
            set(challenges) - set(task_files)
        ),
        "tasks_without_telemetry_or_result_files": sorted(
            set(challenges) - accounted_tasks
        ),
        "timed_out_tasks": sorted(timed_out_tasks),
        "stale_files": sorted(stale_files)[:100],
        "telemetry_records_all_history": len(records),
        "telemetry_pass_counts_all_history": pass_counts,
        "passed": (
            not stale_files
            and not (set(challenges) - accounted_tasks)
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(
        f"tasks_with_files={report['tasks_with_result_files']}/"
        f"{report['expected_tasks']} "
        f"files={report['result_files']} "
        f"stale={len(stale_files)} "
        f"passed={report['passed']}"
    )
    print("wrote", args.output)


if __name__ == "__main__":
    main()
