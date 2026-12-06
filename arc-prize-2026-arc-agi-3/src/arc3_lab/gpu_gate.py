"""Fail-closed GPU availability checks for acceleration experiments."""

from __future__ import annotations

import csv
import subprocess
from pathlib import Path
from typing import Any, Callable


class GpuGateError(RuntimeError):
    """Raised when GPU state cannot be queried reliably."""


Runner = Callable[..., subprocess.CompletedProcess[str]]


def _run(
    runner: Runner,
    command: list[str],
) -> str:
    try:
        result = runner(
            command,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise GpuGateError(f"cannot run nvidia-smi: {exc}") from exc
    if result.returncode:
        detail = (result.stderr or result.stdout or "").strip()
        raise GpuGateError(
            f"nvidia-smi exited {result.returncode}: {detail}"
        )
    return result.stdout.strip()


def _csv_rows(text: str) -> list[list[str]]:
    return [
        [column.strip() for column in row]
        for row in csv.reader(text.splitlines())
        if row and any(column.strip() for column in row)
    ]


def _arc2_pids(proc_root: Path) -> list[int]:
    pids = []
    if not proc_root.is_dir():
        return pids
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            command = (entry / "cmdline").read_bytes().replace(
                b"\0", b" "
            )
        except (OSError, PermissionError):
            continue
        if b"arc-prize-2026-arc-agi-2" in command:
            pids.append(int(entry.name))
    return sorted(pids)


def check_gpu_gate(
    *,
    max_used_mib: int = 512,
    runner: Runner = subprocess.run,
    proc_root: Path = Path("/proc"),
) -> dict[str, Any]:
    """Return a report whose ``ok`` field authorizes an exclusive GPU run."""

    gpu_text = _run(
        runner,
        [
            "nvidia-smi",
            "--query-gpu=index,name,compute_cap,memory.used,memory.total",
            "--format=csv,noheader,nounits",
        ],
    )
    app_text = _run(
        runner,
        [
            "nvidia-smi",
            "--query-compute-apps=pid,process_name,used_memory",
            "--format=csv,noheader,nounits",
        ],
    )
    gpus = []
    for row in _csv_rows(gpu_text):
        if len(row) != 5:
            raise GpuGateError(f"unexpected GPU row: {row}")
        gpus.append(
            {
                "index": int(row[0]),
                "name": row[1],
                "compute_capability": row[2],
                "memory_used_mib": int(float(row[3])),
                "memory_total_mib": int(float(row[4])),
            }
        )
    applications = []
    for row in _csv_rows(app_text):
        if len(row) != 3:
            raise GpuGateError(f"unexpected compute-app row: {row}")
        applications.append(
            {
                "pid": int(row[0]),
                "process_name": row[1],
                "used_memory_mib": int(float(row[2])),
            }
        )
    arc2_pids = _arc2_pids(proc_root)
    blockers = []
    if applications:
        blockers.append(
            "GPU compute applications are active: "
            + ", ".join(
                f"{item['pid']} ({item['process_name']})"
                for item in applications
            )
        )
    if arc2_pids:
        blockers.append(
            "ARC2 processes are live: " + ", ".join(map(str, arc2_pids))
        )
    heavy_gpus = [
        item
        for item in gpus
        if item["memory_used_mib"] > max_used_mib
    ]
    if heavy_gpus:
        blockers.append(
            "GPU memory exceeds the idle threshold: "
            + ", ".join(
                f"gpu{item['index']}={item['memory_used_mib']}MiB"
                for item in heavy_gpus
            )
        )
    return {
        "ok": not blockers,
        "max_used_mib": max_used_mib,
        "gpus": gpus,
        "compute_applications": applications,
        "arc2_pids": arc2_pids,
        "blockers": blockers,
        "rule": "utilization=0 is not sufficient; memory and live processes must also be idle",
    }
