#!/usr/bin/env python3
"""Watch the ARC2 structural-semantic dev kernel without scoring."""

from __future__ import annotations

import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path("/root/autodl-tmp")
OUT = ROOT / "arc2_structural_semantic_v2_dev_watch"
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
KERNEL = "intoxicatinglips/arc2-evgen-structural-semantic"
VERSION = 2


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


def run(command: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def status() -> str:
    result = run([KAGGLE, "kernels", "status", KERNEL], timeout=180)
    text = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode != 0:
        return f"STATUS_ERROR:{text[-1000:]}"
    if 'has status "' not in text:
        return f"UNKNOWN:{text[-1000:]}"
    return text.split('has status "', 1)[1].split('"', 1)[0]


def fetch_output() -> dict[str, Any]:
    output_dir = OUT / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    result = run(
        [
            KAGGLE,
            "kernels",
            "output",
            KERNEL,
            "-p",
            str(output_dir),
            "-o",
        ],
        timeout=300,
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
        first_poll = time.time() + INITIAL_WAIT_SECONDS
        state = {
            "started_at": now(),
            "first_poll_not_before_utc": datetime.fromtimestamp(
                first_poll,
                timezone.utc,
            ).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "kernel": KERNEL,
            "version": VERSION,
            "status": "waiting",
            "terminal": False,
            "output_fetched": False,
            "scoring_authorized": False,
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
        observed = status()
        state["status"] = observed
        state["last_observed_at"] = now()
        log(f"status={observed}")
        if observed in TERMINAL:
            state["terminal"] = True
            state["terminal_at"] = now()
            state["output"] = fetch_output()
            state["output_fetched"] = (
                state["output"]["returncode"] == 0
            )
            log(
                "terminal="
                + observed
                + " output_rc="
                + str(state["output"]["returncode"])
            )
            write_state(state)
            log("watcher_complete_no_scoring")
            return
        write_state(state)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
