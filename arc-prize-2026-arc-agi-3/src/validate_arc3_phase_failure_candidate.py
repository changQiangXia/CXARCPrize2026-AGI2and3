"""Validate the phase-aware failure-memory candidate artifact."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANDIDATE = (
    ROOT
    / "kaggle_kernels"
    / "candidate_duck_memory_fork_retry_frontier_epistemic_lean_phasefail"
)
NOTEBOOK_NAME = "candidate_duck_memory_fork_retry_frontier_epistemic.ipynb"
RUNTIME_MARKER = "%%writefile /kaggle/arc3_runtime_postprocess.py\n"
RUNTIME_MODULE = ROOT / "src" / "arc3_runtime_postprocess.py"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_PHASE_FAILURE_CANDIDATE_READINESS.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def validate(
    candidate_dir: Path = DEFAULT_CANDIDATE,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    notebook_text = "\n".join(source(cell) for cell in notebook["cells"])
    runtime_cells = [
        source(cell)
        for cell in notebook["cells"]
        if source(cell).startswith(RUNTIME_MARKER)
    ]
    runtime_source = (
        runtime_cells[0][len(RUNTIME_MARKER) :]
        if len(runtime_cells) == 1
        else ""
    )
    checks = {
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "correct_code_file": metadata.get("code_file") == NOTEBOOK_NAME,
        "private_kernel": bool(metadata.get("is_private")),
        "internet_disabled": not bool(metadata.get("enable_internet")),
        "notebook_hash_matches": (
            manifest["files"]["notebook"]["sha256"]
            == sha256(notebook_path)
        ),
        "metadata_hash_matches": (
            manifest["files"]["metadata"]["sha256"]
            == sha256(metadata_path)
        ),
        "runtime_hash_matches": (
            manifest["files"]["runtime_module"]["sha256"]
            == sha256(RUNTIME_MODULE)
        ),
        "runtime_module_embedded_once": len(runtime_cells) == 1,
        "runtime_module_embedded_exactly": (
            runtime_source == RUNTIME_MODULE.read_text(encoding="utf-8")
        ),
        "phase_guard_enabled_once": (
            notebook_text.count(
                'os.environ.setdefault("ARC3_PHASE_FAILURE_GUARD", "1")'
            )
            == 1
        ),
        "phase_hints_disabled_once": (
            notebook_text.count(
                'os.environ.setdefault("ARC3_PHASE_FAILURE_HINTS", "0")'
            )
            == 1
        ),
        "phase_history_is_three": (
            notebook_text.count(
                'os.environ.setdefault("ARC3_PHASE_FAILURE_HISTORY", "3")'
            )
            == 1
        ),
        "phase_memory_is_bounded": (
            notebook_text.count(
                'os.environ.setdefault("ARC3_PHASE_FAILURE_MAX_KEYS", "128")'
            )
            == 1
        ),
        "phase_hint_limit_is_two": (
            notebook_text.count(
                'os.environ.setdefault("ARC3_PHASE_FAILURE_HINT_LIMIT", "2")'
            )
            == 1
        ),
        "learned_effect_prior_off": (
            'os.environ.setdefault("ARC3_EPISTEMIC_EFFECT_MODEL", "0")'
            in notebook_text
        ),
        "learned_click_prior_off": (
            'os.environ.setdefault("ARC3_EPISTEMIC_CLICK_MODEL", "0")'
            in notebook_text
        ),
        "failure_memory_override_documented": (
            "repeat it once more to override" in runtime_source
            or "one explicit immediate reissue" in notebook_text
        ),
        "no_submission_call": "competition_submit" not in notebook_text,
    }
    compile_error: str | None = None
    try:
        compile(runtime_source, "<embedded-runtime-module>", "exec")
        checks["runtime_module_compiles"] = True
    except SyntaxError as exc:
        checks["runtime_module_compiles"] = False
        compile_error = str(exc)
    failed = [name for name, ok in checks.items() if not ok]
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate_dir),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_local_ab": not failed,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "Complete-engine evaluation is missing and explicit user approval "
            "is required before any kernel push."
        ),
        "compile_error": compile_error,
    }
    destination = output or DEFAULT_OUTPUT
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=DEFAULT_CANDIDATE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.candidate, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
