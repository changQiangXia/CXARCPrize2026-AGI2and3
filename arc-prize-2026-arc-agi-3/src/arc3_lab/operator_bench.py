"""Guarded runner for exact-shape SGLang operator microbenchmarks."""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .gpu_gate import check_gpu_gate


class OperatorBenchError(RuntimeError):
    """Raised when an operator benchmark is unsafe or incomplete."""


@dataclass(frozen=True)
class OperatorCase:
    case_id: str
    script: str
    args: tuple[str, ...]
    purpose: str


Gate = Callable[..., dict[str, Any]]
Runner = Callable[..., subprocess.CompletedProcess[str]]

_GDN_BATCH_RE = re.compile(
    r"B=(?P<batch>\d+)\s+packed=(?P<packed_ms>[0-9.]+)\s*ms"
)
_GDN_REPLAY_RE = re.compile(
    r"L=(?P<length>\d+)\s+replay=(?P<replay_ms>[0-9.]+)\s*ms\s+"
    r"speedup=(?P<speedup>[0-9.]+)x\s+"
    r"state-traffic=(?P<state_traffic>[0-9.]+)x"
)


def default_operator_cases() -> list[OperatorCase]:
    """Return the first-wave exact-shape cases in execution order."""

    return [
        OperatorCase(
            case_id="gdn_replayssm_decode_b10",
            script="benchmark/kernels/attention/bench_gdn_replayssm_decode.py",
            args=(
                "--hv",
                "48",
                "--h",
                "16",
                "--k",
                "128",
                "--v",
                "128",
                "--batch-sizes",
                "10",
                "--ls",
                "4",
                "8",
                "16",
                "--dtype",
                "bf16",
            ),
            purpose=(
                "Compare packed GDN decode with ReplaySSM at the exact ARC3 "
                "value-head and batch shape."
            ),
        ),
        OperatorCase(
            case_id="qsa_indexer_prep",
            script=(
                "test/registered/kernels/benchmark/attention/"
                "bench_qsa_indexer.py"
            ),
            args=(),
            purpose=(
                "Compare eager and fused QSA index preparation at decode "
                "shape and an 8k prefill shape."
            ),
        ),
        OperatorCase(
            case_id="causal_conv1d_aot_jit",
            script=(
                "test/registered/kernels/benchmark/mamba/"
                "bench_causal_conv1d.py"
            ),
            args=(),
            purpose=(
                "Compare AOT and JIT causal-convolution kernels. This is a "
                "diagnostic because the upstream dimensions are not all ARC3 "
                "exact shapes."
            ),
        ),
    ]


def build_operator_manifest(
    repo: Path,
    *,
    python_executable: str,
    cases: list[OperatorCase] | None = None,
) -> dict[str, Any]:
    repo = Path(repo).resolve()
    if not repo.is_dir():
        raise OperatorBenchError(f"SGLang repo not found: {repo}")
    selected = cases or default_operator_cases()
    commands = []
    missing = []
    for case in selected:
        script = repo / case.script
        if not script.is_file():
            missing.append(str(script))
        command = [
            python_executable,
            str(script),
            *case.args,
        ]
        commands.append(
            {
                **asdict(case),
                "command": command,
                "command_shell": shlex.join(command),
            }
        )
    if missing:
        raise OperatorBenchError(
            "required benchmark sources are missing: " + ", ".join(missing)
        )
    return {
        "format_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "dry_run",
        "repo": str(repo),
        "python": python_executable,
        "gpu_gate": None,
        "cases": commands,
        "claim_boundary": (
            "Local microbench results do not establish RTX PRO 6000 or "
            "end-to-end ARC3 speedup."
        ),
    }


def parse_gdn_replayssm_output(text: str) -> dict[str, Any]:
    """Parse the pinned ReplaySSM benchmark's human-readable matrix."""

    batches = []
    current: dict[str, Any] | None = None
    for line in text.splitlines():
        if match := _GDN_BATCH_RE.search(line):
            current = {
                "batch": int(match["batch"]),
                "packed_ms": float(match["packed_ms"]),
                "replay": [],
            }
            batches.append(current)
            continue
        if match := _GDN_REPLAY_RE.search(line):
            if current is None:
                raise OperatorBenchError(
                    "ReplaySSM result appeared before a batch header"
                )
            current["replay"].append(
                {
                    "ring_length": int(match["length"]),
                    "replay_ms": float(match["replay_ms"]),
                    "speedup": float(match["speedup"]),
                    "state_traffic_ratio": float(
                        match["state_traffic"]
                    ),
                }
            )
    if not batches:
        raise OperatorBenchError(
            "no ReplaySSM benchmark results found in stdout"
        )
    return {"batches": batches}


def execute_operator_benchmarks(
    repo: Path,
    output_dir: Path,
    *,
    python_executable: str = sys.executable,
    cases: list[OperatorCase] | None = None,
    gate: Gate = check_gpu_gate,
    runner: Runner = subprocess.run,
    timeout_seconds: int = 1800,
) -> dict[str, Any]:
    """Execute microbenchmarks only after the resource gate passes."""

    manifest = build_operator_manifest(
        repo,
        python_executable=python_executable,
        cases=cases,
    )
    gate_result = gate(max_used_mib=512)
    manifest["gpu_gate"] = gate_result
    if not gate_result.get("ok"):
        manifest["status"] = "blocked_by_gpu_gate"
        raise OperatorBenchError(
            "GPU gate blocked operator benchmarks: "
            + "; ".join(gate_result.get("blockers") or ["unknown blocker"])
        )

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest["status"] = "completed"
    for item in manifest["cases"]:
        case_dir = output_dir / item["case_id"]
        case_dir.mkdir(parents=True, exist_ok=True)
        try:
            result = runner(
                item["command"],
                cwd=repo,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            item["exit_code"] = None
            item["error"] = str(exc)
            manifest["status"] = "failed"
            (case_dir / "stderr.log").write_text(
                str(exc) + "\n",
                encoding="utf-8",
            )
            continue
        item["exit_code"] = result.returncode
        (case_dir / "stdout.log").write_text(
            result.stdout,
            encoding="utf-8",
        )
        (case_dir / "stderr.log").write_text(
            result.stderr,
            encoding="utf-8",
        )
        if item["case_id"] == "gdn_replayssm_decode_b10":
            if result.returncode == 0:
                try:
                    item["parsed"] = parse_gdn_replayssm_output(
                        result.stdout
                    )
                except OperatorBenchError as exc:
                    item["parse_error"] = str(exc)
                    manifest["status"] = "failed"
            else:
                try:
                    item["parsed"] = parse_gdn_replayssm_output(
                        result.stdout
                    )
                except OperatorBenchError:
                    pass
        if result.returncode:
            manifest["status"] = "failed"
    manifest_file = output_dir / "benchmark_manifest.json"
    manifest_file.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest
