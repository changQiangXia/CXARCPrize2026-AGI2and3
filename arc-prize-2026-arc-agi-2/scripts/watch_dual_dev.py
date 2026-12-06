#!/usr/bin/env python3
"""After a 60-minute quiet period, monitor the two active dev kernels.

The monitor is intentionally conservative about polling and retrying: it never
pushes or retries a kernel. Per the user's latest policy, every terminal
``COMPLETE`` dev kernel is submitted to scoring once; output/schema checks are
recorded as diagnostics but do not block that submission.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path("/root/autodl-tmp")
OUT = ROOT / "arc2_dual_dev_watch"
LOG = OUT / "watch.log"
STATE = OUT / "state.json"
KAGGLE = "/root/miniconda3/envs/kaggle/bin/kaggle"
WAIT_SECONDS = 60 * 60
POLL_SECONDS = 10 * 60

JOBS = {
    "arc2": {
        "competition": "arc-prize-2026-arc-agi-2",
        "kernel": "intoxicatinglips/arc2-koushik-v1-astra-expert",
        "version": 4,
        "submission": "submission.json",
        "output_dir": OUT / "arc2_outputs",
        "output_pattern": r"(submission\.json|astra_expert_diagnostics\.json)$",
    },
    "arc3": {
        "competition": "arc-prize-2026-arc-agi-3",
        "kernel": "intoxicatinglips/arc3-agi-boys-v83-startup-safe",
        "version": 2,
        "submission": "submission.parquet",
        "output_dir": OUT / "arc3_outputs",
        "output_pattern": r"submission\.parquet$",
    },
}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_state(state: dict[str, Any]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(state, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp.replace(STATE)


def log(message: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(f"{now()} {message}\n")
        handle.flush()


def run(cmd: list[str], timeout: int = 180) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def latest_file(root: Path, name: str) -> Path | None:
    files = sorted(
        root.rglob(name),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    return files[0] if files else None


def validate_arc2(output_dir: Path) -> tuple[bool, str]:
    submission_path = latest_file(output_dir, "submission.json")
    if submission_path is None:
        return False, "submission.json missing"
    try:
        submission = json.loads(submission_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, f"submission.json parse failed: {exc}"
    challenges_path = (
        ROOT
        / "arc-prize-2026-arc-agi-2"
        / "input"
        / "arc-agi_evaluation_challenges.json"
    )
    try:
        expected_tasks = set(json.loads(challenges_path.read_text()))
    except Exception as exc:
        return False, f"challenge set unreadable: {exc}"
    if set(submission) != expected_tasks:
        return False, "submission task set mismatch"
    for task, outputs in submission.items():
        if not isinstance(outputs, list):
            return False, f"{task}: outputs not a list"
        for index, row in enumerate(outputs):
            if not isinstance(row, dict):
                return False, f"{task}_{index}: row not an object"
            for attempt in ("attempt_1", "attempt_2"):
                grid = row.get(attempt)
                if (
                    not isinstance(grid, list)
                    or not grid
                    or not isinstance(grid[0], list)
                    or not 1 <= len(grid) <= 30
                    or not 1 <= len(grid[0]) <= 30
                ):
                    return False, f"{task}_{index}: malformed {attempt}"
                width = len(grid[0])
                if any(
                    len(line) != width
                    or any(not isinstance(value, int) or not 0 <= value <= 9 for value in line)
                    for line in grid
                ):
                    return False, f"{task}_{index}: invalid {attempt} grid"
    diagnostics = latest_file(output_dir, "astra_expert_diagnostics.json")
    if diagnostics is None:
        return False, "Astra diagnostics missing"
    try:
        diagnostic_data = json.loads(diagnostics.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, f"Astra diagnostics parse failed: {exc}"
    promoted = {
        key: value
        for key, value in diagnostic_data.items()
        if isinstance(value, dict)
        and value.get("status") == "promoted_to_attempt_2"
    }
    if set(promoted) != {"0934a4d8:0"}:
        return False, f"unexpected Astra promotions: {sorted(promoted)}"
    baseline_path = latest_file(output_dir, "qwen_baseline_submission.json")
    if baseline_path is None:
        return False, "qwen_baseline_submission.json missing"
    try:
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, f"qwen baseline parse failed: {exc}"
    if set(baseline) != expected_tasks:
        return False, "qwen baseline task set mismatch"
    promoted_task, promoted_index = "0934a4d8", 0
    if (
        submission[promoted_task][promoted_index]["attempt_2"]
        == baseline[promoted_task][promoted_index]["attempt_2"]
    ):
        return False, "Astra promotion did not change attempt_2"
    for task, outputs in submission.items():
        if len(outputs) != len(baseline[task]):
            return False, f"{task}: baseline output count mismatch"
        for index, row in enumerate(outputs):
            before = baseline[task][index]
            if row["attempt_1"] != before["attempt_1"]:
                return False, f"{task}_{index}: attempt_1 changed"
            if row["attempt_2"] != before["attempt_2"]:
                key = f"{task}:{index}"
                if key not in promoted:
                    return False, f"{task}_{index}: unexplained attempt_2 change"
    return True, str(submission_path)


def validate_arc3(output_dir: Path) -> tuple[bool, str]:
    submission_path = latest_file(output_dir, "submission.parquet")
    if submission_path is None or submission_path.stat().st_size <= 0:
        return False, "submission.parquet missing or empty"
    try:
        import pandas as pd  # noqa: PLC0415

        frame = pd.read_parquet(submission_path)
        required = {"row_id", "game_id", "end_of_game", "score"}
        if frame.empty or not required.issubset(frame.columns):
            return False, "submission.parquet schema is invalid"
        if frame["row_id"].isna().any() or frame["game_id"].isna().any():
            return False, "submission.parquet has empty identifiers"
        if frame["row_id"].duplicated().any():
            return False, "submission.parquet has duplicate row_id values"
    except Exception as exc:
        return False, f"submission.parquet parse failed: {exc}"
    return True, str(submission_path)


def submit(job: dict[str, Any]) -> tuple[bool, str]:
    cmd = [
        KAGGLE,
        "competitions",
        "submit",
        job["competition"],
        "-k",
        job["kernel"],
        "-v",
        str(job["version"]),
        "-f",
        job["submission"],
        "-m",
        f"auto scoring after verified dev: {job['kernel']} v{job['version']}",
    ]
    result = run(cmd, timeout=240)
    text = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        return False, f"submit rc={result.returncode}: {text[-2000:]}"
    return True, text[-4000:]


def fetch_output(job: dict[str, Any], slot: str) -> tuple[bool, str]:
    output_dir = Path(job["output_dir"]) / slot
    output_dir.mkdir(parents=True, exist_ok=True)
    result = run(
        [
            KAGGLE,
            "kernels",
            "output",
            job["kernel"],
            "-p",
            str(output_dir),
            "-o",
            "--file-pattern",
            str(job["output_pattern"]),
        ],
        timeout=300,
    )
    text = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        return False, f"output rc={result.returncode}: {text[-2000:]}"
    return True, str(output_dir)


def archive_failure(
    job: dict[str, Any],
    *,
    name: str,
    attempt: int,
    status: str,
) -> tuple[bool, str]:
    """Preserve a terminal failure even when Kaggle output is incomplete."""
    archive_dir = Path(job["output_dir"]) / f"failure_attempt_{attempt}"
    archive_dir.mkdir(parents=True, exist_ok=True)
    result = run(
        [
            KAGGLE,
            "kernels",
            "output",
            job["kernel"],
            "-p",
            str(archive_dir),
            "-o",
        ],
        timeout=300,
    )
    text = (result.stdout + "\n" + result.stderr).strip()
    record = {
        "recorded_at_utc": now(),
        "name": name,
        "kernel": job["kernel"],
        "expected_version": job["version"],
        "status": status,
        "output_command_returncode": result.returncode,
        "output_command_detail": text[-8000:],
        "archive_dir": str(archive_dir),
        "note": "Terminal failure archived; no kernel retry and no scoring submission.",
    }
    (archive_dir / "failure_record.json").write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    if result.returncode != 0:
        return False, f"output rc={result.returncode}: {text[-2000:]}"
    return True, str(archive_dir)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if STATE.is_file():
        state = json.loads(STATE.read_text(encoding="utf-8"))
    else:
        state = {
            "started_at": now(),
            "first_poll_not_before_utc": datetime.fromtimestamp(
                time.time() + WAIT_SECONDS,
                timezone.utc,
            ).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "jobs": {
                name: {
                    "status": "waiting",
                    "submitted": False,
                    "last_observed": None,
                }
                for name in JOBS
            },
        }
    write_state(state)
    log(
        f"watcher_started first_poll_not_before="
        f"{state['first_poll_not_before_utc']}"
    )
    first_poll = datetime.strptime(
        state["first_poll_not_before_utc"],
        "%Y-%m-%dT%H:%M:%SZ",
    ).replace(tzinfo=timezone.utc)
    wait_seconds = max(0.0, first_poll.timestamp() - time.time())
    time.sleep(wait_seconds)
    attempt = 0
    while True:
        attempt += 1
        for name, job in JOBS.items():
            record = state["jobs"][name]
            if record["submitted"] or record.get("terminal_failure"):
                continue
            status_result = run(
                [
                    KAGGLE,
                    "kernels",
                    "status",
                    job["kernel"],
                ],
                timeout=120,
            )
            status_text = (
                status_result.stdout + "\n" + status_result.stderr
            ).strip()
            record["last_observed"] = now()
            record["status"] = status_text
            log(f"{name} status: {status_text}")
            if "KernelWorkerStatus.COMPLETE" not in status_text:
                if any(
                    marker in status_text
                    for marker in (
                        "KernelWorkerStatus.ERROR",
                        "KernelWorkerStatus.CANCEL_ACKNOWLEDGED",
                        "KernelWorkerStatus.CANCELED",
                    )
                ):
                    record["terminal_failure"] = True
                    archived, archive_detail = archive_failure(
                        job,
                        name=name,
                        attempt=attempt,
                        status=status_text,
                    )
                    record["failure_archive"] = archive_detail
                    record["failure_archive_ok"] = archived
                    log(
                        f"{name}: terminal non-complete; no retry; "
                        f"archive={archived} {archive_detail}"
                    )
                write_state(state)
                continue
            record["status"] = "complete"
            write_state(state)
            fetched, fetch_detail = fetch_output(job, f"attempt_{attempt}")
            log(f"{name} output fetch: {fetched} {fetch_detail}")
            if fetched:
                output_dir = Path(fetch_detail)
                if name == "arc2":
                    valid, detail = validate_arc2(output_dir)
                else:
                    valid, detail = validate_arc3(output_dir)
            else:
                valid, detail = False, fetch_detail
            record["gate_passed"] = valid
            record["gate_detail"] = detail
            log(f"{name} validation: {valid} {detail}; scoring is still authorized after COMPLETE")
            if not valid:
                record["validation_error"] = detail
            submitted, submit_detail = submit(job)
            record["submitted"] = submitted
            record["submit_detail"] = submit_detail
            if submitted:
                record["submitted_at"] = now()
                log(f"{name} SCORING SUBMITTED: {submit_detail}")
            else:
                log(f"{name} scoring submission failed: {submit_detail}")
            write_state(state)
        if all(
            record.get("submitted") or record.get("terminal_failure")
            for record in state["jobs"].values()
        ):
            log("both jobs terminal or submitted; watcher exiting")
            return
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
