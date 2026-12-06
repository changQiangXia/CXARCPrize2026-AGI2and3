"""Validate the action-phase-mod-4 diagnostic against its retry control."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_runtime_postprocess import RuntimeConfig
from src.validate_arc3_phase_guard_arms import (
    direct_assignments,
    source,
)


DEFAULT_CANDIDATE = ROOT / "kaggle_kernels" / "arc3_phase_mod4_diagnostic"
CONTROL_DIR = (
    ROOT
    / "kaggle_kernels"
    / "arc3_phase_guard_arms"
    / "retry_guard_on"
)
CONTROL_NOTEBOOK = CONTROL_DIR / "retry_guard_on.ipynb"
CONTROL_METADATA = CONTROL_DIR / "kernel-metadata.json"
RUNTIME_MODULE = ROOT / "src" / "arc3_runtime_postprocess.py"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_PHASE_MOD4_DIAGNOSTIC_READINESS.json"
PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "phase_mod4_diagnostic_4p.json"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _find_single_cell(
    notebook: dict[str, Any],
    predicate: Any,
    description: str,
) -> int:
    matches = [
        index
        for index, cell in enumerate(notebook["cells"])
        if predicate(cell)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one {description} cell, found {matches}"
        )
    return matches[0]


def validate(
    candidate_dir: Path = DEFAULT_CANDIDATE,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_name = "arc3_phase_mod4_diagnostic.ipynb"
    notebook_path = candidate_dir / notebook_name
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    diagnostic_path = candidate_dir / "diagnostic_manifest.json"
    candidate = json.loads(notebook_path.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    control_metadata = json.loads(
        CONTROL_METADATA.read_text(encoding="utf-8")
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    title_index = _find_single_cell(
        candidate,
        lambda cell: cell.get("cell_type") == "markdown"
        and source(cell).startswith(
            "# ARC3 Phase Key Diagnostic: Action Step mod 4"
        ),
        "diagnostic title",
    )
    phase_index = _find_single_cell(
        candidate,
        lambda cell: "ARC3_PHASE_GUARD_STATUS" in source(cell)
        and "phase.install(" in source(cell),
        "phase activation",
    )
    diff_indices = [
        index
        for index, (left, right) in enumerate(
            zip(control["cells"], candidate["cells"], strict=True)
        )
        if left != right
    ]
    phase_source = source(candidate["cells"][phase_index])
    phase_env = direct_assignments(phase_source)
    control_phase_env = direct_assignments(
        source(control["cells"][phase_index])
    )
    expected_phase_env = {
        **control_phase_env,
        "ARC3_PHASE_FAILURE_KEY_MODE": "action_phase",
        "ARC3_PHASE_FAILURE_PHASE_PERIOD": "4",
    }
    runtime_config = RuntimeConfig.from_env(phase_env)
    control_runtime_config = RuntimeConfig.from_env(control_phase_env)
    runtime_cells = [
        cell
        for cell in candidate["cells"]
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_runtime_postprocess.py\n"
        )
    ]
    runtime_source = (
        source(runtime_cells[0])[
            len("%%writefile /kaggle/arc3_runtime_postprocess.py\n") :
        ]
        if len(runtime_cells) == 1
        else ""
    )
    expected_metadata = {
        **control_metadata,
        "id": "intoxicatinglips/arc3-phase-mod4-diagnostic",
        "title": "ARC3 Phase Key Diagnostic: Action Mod 4",
        "code_file": notebook_name,
    }
    notebook_text = "\n".join(
        source(cell) for cell in candidate["cells"]
    )
    compile_error = None
    try:
        compile(runtime_source, "<phase-mod4-runtime>", "exec")
        runtime_compiles = True
    except SyntaxError as exc:
        runtime_compiles = False
        compile_error = str(exc)
    checks = {
        "candidate_notebook_exists": notebook_path.is_file(),
        "candidate_metadata_exists": metadata_path.is_file(),
        "candidate_manifest_exists": manifest_path.is_file(),
        "diagnostic_manifest_exists": diagnostic_path.is_file(),
        "same_notebook_shape": len(candidate["cells"])
        == len(control["cells"]),
        "only_title_and_phase_activation_differ": diff_indices
        == [title_index, phase_index],
        "runtime_module_once": len(runtime_cells) == 1,
        "runtime_module_exact": runtime_source
        == RUNTIME_MODULE.read_text(encoding="utf-8"),
        "runtime_module_compiles": runtime_compiles,
        "phase_env_matches": phase_env == expected_phase_env,
        "control_is_context_mode": (
            control_runtime_config.phase_failure_key_mode == "context"
        ),
        "diagnostic_is_action_phase": (
            runtime_config.phase_failure_key_mode == "action_phase"
            and runtime_config.phase_failure_phase_period == 4
        ),
        "phase_guard_enabled": runtime_config.phase_failure_guard,
        "hints_disabled": not runtime_config.phase_failure_hints,
        "latch_disabled": not runtime_config.immediate_repeat_latch,
        "first_action_guard_disabled": (
            not runtime_config.first_action_guard
        ),
        "phase_memory_bounded": runtime_config.phase_failure_max_keys == 128,
        "phase_history_three": runtime_config.phase_failure_history == 3,
        "unique_status_path": (
            "/kaggle/working/phase_mod4_install_status.json"
            in phase_source
        ),
        "metadata_matches": metadata == expected_metadata,
        "private_kernel": bool(metadata.get("is_private")),
        "gpu_enabled": bool(metadata.get("enable_gpu")),
        "internet_disabled": not bool(metadata.get("enable_internet")),
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "no_submission_call": "competition_submit" not in notebook_text,
        "no_credentials": not any(
            marker in notebook_text
            for marker in ("KAGGLE_KEY", "KAGGLE_API_TOKEN", "kaggle.json")
        ),
        "manifest_notebook_hash": manifest["files"][
            "notebook_sha256"
        ]
        == sha256(notebook_path),
        "manifest_metadata_hash": manifest["files"][
            "metadata_sha256"
        ]
        == sha256(metadata_path),
        "manifest_runtime_hash": manifest["files"][
            "runtime_module_sha256"
        ]
        == sha256(RUNTIME_MODULE),
        "manifest_control_notebook_hash": manifest["files"][
            "control_notebook_sha256"
        ]
        == sha256(CONTROL_NOTEBOOK),
        "manifest_control_metadata_hash": manifest["files"][
            "control_metadata_sha256"
        ]
        == sha256(CONTROL_METADATA),
        "plan_status_local_ready": plan.get("status")
        == "local_ready_remote_not_started",
        "plan_candidate_matches": plan["shared"]["candidate"]
        == "kaggle_kernels/arc3_phase_mod4_diagnostic",
        "plan_control_matches": plan["shared"]["control"]
        == "kaggle_kernels/arc3_phase_guard_arms/retry_guard_on",
        "plan_target_passes_four": (
            plan["shared"]["target_passes_per_arm"] == 4
        ),
        "plan_result_gate_present": (
            plan["shared"]["result_gate"] == "src/arc3_phase_mod4_gate.py"
            and (ROOT / plan["shared"]["result_gate"]).is_file()
        ),
        "plan_stage0_gate_present": (
            plan["shared"]["stage0_gate"]
            == "src/arc3_phase_mod4_stage0_gate.py"
            and (ROOT / plan["shared"]["stage0_gate"]).is_file()
        ),
        "plan_stage0_is_one_pass": (
            plan["execution_protocol"]["stage0_passes_per_arm"] == 1
            and plan["execution_protocol"]["stage0_score_gate"] is False
        ),
        "plan_fixed_retry": (
            plan["fixed"]["ARC3_HP_LEVEL1_RETRY"] == "1"
            and plan["fixed"]["ARC3_HP_LEVEL1_RETRY_ACTIONS"] == "140"
        ),
        "plan_known_risk_matches_evidence": (
            plan["known_risk"]["game"] == "sk48"
            and plan["known_risk"]["first_action_num"] == 205
            and plan["known_risk"]["later_action_num"] == 209
        ),
    }
    failed = [name for name, ok in checks.items() if not ok]
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate_dir),
        "control": str(CONTROL_DIR),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_local_pair": not failed,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "The matched control/diagnostic pair has not been run, and "
            "explicit user approval is required for remote dev."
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
