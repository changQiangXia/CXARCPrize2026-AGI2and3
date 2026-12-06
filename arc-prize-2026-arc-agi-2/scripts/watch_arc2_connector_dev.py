#!/usr/bin/env python3
"""Watch the two connector dev kernels without submitting scoring."""

from __future__ import annotations

import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path("/root/autodl-tmp")
OUT = ROOT / "arc2_connector_dev_watch"
STATE_PATH = OUT / "state.json"
LOG_PATH = OUT / "watch.log"
KAGGLE = "/root/miniconda3/envs/kaggle/bin/kaggle"
INITIAL_WAIT_SECONDS = 60 * 60
POLL_SECONDS = 10 * 60
TERMINAL = {
    "KernelWorkerStatus.COMPLETE",
    "KernelWorkerStatus.ERROR",
    "KernelWorkerStatus.CANCEL_ACKNOWLEDGED",
}
JOBS = {
    "production": {
        "kernel": "intoxicatinglips/arc2-koushik-object-union-connector",
        "version": 1,
    },
    "diagnostic": {
        "kernel": "intoxicatinglips/arc2-connector-dev-diagnostic",
        "version": 1,
    },
}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(message: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(f"{now()} {message}\n")


def write_state(state: dict[str, Any]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    temporary = STATE_PATH.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(state, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(STATE_PATH)


def run(command: list[str], timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def status(kernel: str) -> str:
    result = run([KAGGLE, "kernels", "status", kernel])
    text = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        return f"STATUS_ERROR:{text[-1000:]}"
    if 'has status "' not in text:
        return f"UNKNOWN:{text[-1000:]}"
    return text.split('has status "', 1)[1].split('"', 1)[0]


def fetch_output(kernel: str, output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    result = run(
        [
            KAGGLE,
            "kernels",
            "output",
            kernel,
            "-p",
            str(output_dir),
            "-o",
        ],
        timeout=600,
    )
    text = (result.stdout + "\n" + result.stderr).strip()
    return {
        "returncode": result.returncode,
        "detail": text[-4000:],
        "output_dir": str(output_dir),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if STATE_PATH.is_file():
        state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    else:
        state = {
            "started_at": now(),
            "first_poll_not_before_utc": datetime.fromtimestamp(
                time.time() + INITIAL_WAIT_SECONDS,
                timezone.utc,
            ).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "jobs": {
                name: {
                    "kernel": job["kernel"],
                    "version": job["version"],
                    "status": "waiting",
                    "terminal": False,
                    "output_fetched": False,
                }
                for name, job in JOBS.items()
            },
            "scoring_submission_authorized": False,
        }
    write_state(state)
    log(
        "watcher_started first_poll_not_before="
        + state["first_poll_not_before_utc"]
    )
    first_poll = datetime.strptime(
        state["first_poll_not_before_utc"],
        "%Y-%m-%dT%H:%M:%SZ",
    ).replace(tzinfo=timezone.utc)
    time.sleep(max(0.0, first_poll.timestamp() - time.time()))
    while True:
        for name, job in JOBS.items():
            record = state["jobs"][name]
            if record["terminal"]:
                continue
            observed = status(job["kernel"])
            record["status"] = observed
            record["last_observed_at"] = now()
            log(f"{name} status={observed}")
            if observed in TERMINAL:
                record["terminal"] = True
                record["terminal_at"] = now()
                record["output"] = fetch_output(
                    job["kernel"],
                    OUT / name / f"v{job['version']}",
                )
                record["output_fetched"] = (
                    record["output"]["returncode"] == 0
                )
                log(
                    f"{name} terminal={observed} "
                    f"output_rc={record['output']['returncode']}"
                )
        write_state(state)
        if all(record["terminal"] for record in state["jobs"].values()):
            log("watcher_complete")
            return
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
