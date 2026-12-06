"""Validate the persistent checked-plan helper challenger."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from src.build_arc3_agi_boys_tree_effect_safe_arbiter_checked_plan_helper_candidate import (
    ACTIVATION_CELL_INDEX,
    BASE_NOTEBOOK,
    BASE_NOTEBOOK_SHA256,
    HELPER_SOURCE,
    KERNEL_ID,
    KERNEL_TITLE,
    MODULE_CELL_INDEX,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    build_metadata,
    build_module_source,
    build_notebook,
)
from src.arc3_checked_plan_helper import CHECKED_PLAN_SOURCE


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = (
    ROOT
    / "research"
    / "work"
    / "the_agi_boys_patched"
    / "ARC3-Inference"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _compile_cell(source: str) -> None:
    if source.startswith("%%writefile"):
        source = source.split("\n", 1)[1]
    compile(source, "<candidate-cell>", "exec")


def _restore_helper_contract() -> dict[str, Any]:
    environment = dict(os.environ)
    environment["PYTHONPATH"] = os.pathsep.join(
        [
            str(HARNESS_ROOT),
            environment.get("PYTHONPATH", ""),
        ]
    )
    code = r'''
import json
from inference.utils.retained_functions import restore_functions
source = __SOURCE__
calls = []
def action(value):
    calls.append(value)
    return {"executed": True, "gameplay_changed": True}
namespace = {"action": action}
kept, rejected = restore_functions(
    [source],
    namespace,
    set(namespace) | {
        "dict", "isinstance", "len", "list", "next", "zip",
        "ValueError", "TypeError",
    },
)
result = namespace["checked_plan"](
    ["UP"],
    [{"x": 1}],
    lambda: {"x": 1},
)
print(json.dumps({
    "kept": sorted(kept),
    "rejected": rejected,
    "status": result["status"],
    "calls": calls,
}))
'''
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            code.replace("__SOURCE__", repr(CHECKED_PLAN_SOURCE)),
        ],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(completed.stderr or completed.stdout)
    return json.loads(
        [line for line in completed.stdout.splitlines() if line.strip()][-1]
    )


def _sandbox_helper_contract() -> dict[str, Any]:
    environment = dict(os.environ)
    environment["PYTHONPATH"] = os.pathsep.join(
        [
            str(HARNESS_ROOT),
            str(ROOT),
            environment.get("PYTHONPATH", ""),
        ]
    )
    code = r'''
import json
from inference.agent.python_tool_sandbox import run_sandboxed_python
from src.arc3_checked_plan_helper import CHECKED_PLAN_SOURCE
calls = []
def handler(actions, stale_after=None):
    calls.append(
        {"actions": actions, "stale_after": stale_after}
    )
    return {
        "action_result": {
            "executed": True,
            "executed_count": 1,
            "gameplay_changed": True,
        },
        "state": {
            "current_frame": None,
            "history": [],
            "valid_actions": ["UP"],
            "last_action_call_result": {},
        },
    }
result = run_sandboxed_python(
    code='result = checked_plan(["UP"], [{"x": 1}], lambda: {"x": 1})',
    timeout_seconds=5,
    initial_state={
        "current_frame": None,
        "history": [],
        "valid_actions": ["UP"],
    },
    action_handler=handler,
    kept_functions=[CHECKED_PLAN_SOURCE],
    retain_imports=True,
    repair_hints=True,
)
print(json.dumps({"sandbox": result, "host_calls": calls}))
'''
    completed = subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(completed.stderr or completed.stdout)
    return json.loads(
        [line for line in completed.stdout.splitlines() if line.strip()][-1]
    )


def validate(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    base = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    project_root = output_dir.parents[1]
    combined_runtime = json.loads(
        (
            project_root
            / "research"
            / "ARC3_SAFE_ARBITER_CHECKED_PLAN_HELPER_COMBINED_RUNTIME.json"
        ).read_text(encoding="utf-8")
    )
    expected_notebook = build_notebook()
    expected_metadata = build_metadata()
    module_source = _source(notebook["cells"][MODULE_CELL_INDEX])
    activation_source = _source(
        notebook["cells"][ACTIVATION_CELL_INDEX]
    )
    setup_source = _source(notebook["cells"][5])
    changed = [
        index
        for index, (candidate_cell, base_cell) in enumerate(
            zip(notebook["cells"], base["cells"])
        )
        if _source(candidate_cell) != _source(base_cell)
    ]
    helper = _restore_helper_contract()
    sandbox = _sandbox_helper_contract()
    checks = {
        "base_hash_exact": _sha256(BASE_NOTEBOOK)
        == BASE_NOTEBOOK_SHA256,
        "candidate_matches_builder": notebook == expected_notebook,
        "metadata_matches_builder": metadata == expected_metadata,
        "kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "kernel_title_exact": metadata.get("title") == KERNEL_TITLE,
        "private_kernel": metadata.get("is_private") is True,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "competition_attached": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "tree_dataset_attached": (
            "intoxicatinglips/arc3-counterfactual-direction-trees-v1"
            in (metadata.get("dataset_sources") or [])
        ),
        "cell_count_preserved": (
            len(notebook["cells"]) == len(base["cells"])
        ),
        "only_three_cells_changed": changed
        == [0, MODULE_CELL_INDEX, ACTIVATION_CELL_INDEX],
        "step_verification_hint_inherited": (
            setup_source.count("'ARC3_STEP_VERIFICATION_HINT': '1'")
            == 1
        ),
        "safe_arbiter_preserved": (
            "install_safe_arbiter(_sys_agent)" in activation_source
        ),
        "helper_installer_present": (
            "install_checked_plan(_sys_agent)" in activation_source
        ),
        "helper_definition_present": (
            "def checked_plan(actions, expectations, observe, "
            "max_steps=64)" in module_source
        ),
        "helper_source_hash_exact": (
            hashlib.sha256(HELPER_SOURCE.read_bytes()).hexdigest()
            == json.loads(
                (output_dir / "candidate_manifest.json").read_text(
                    encoding="utf-8"
                )
            )["single_treatment"]["helper_source_sha256"]
        ),
        "module_compiles": True,
        "activation_compiles": True,
        "module_matches_builder": module_source
        == build_module_source(),
        "retained_restore_kept": helper["kept"] == ["checked_plan"],
        "retained_restore_no_rejections": helper["rejected"] == [],
        "helper_executes_verified_plan": (
            helper["status"] == "verified"
            and helper["calls"] == [["UP"]]
        ),
        "sandbox_checked_plan_verified": (
            sandbox["sandbox"].get("result", {}).get("status") == "verified"
        ),
        "sandbox_executed_one_action": (
            sandbox["host_calls"]
            == [
                {
                    "actions": [{"action": "UP"}],
                    "stale_after": None,
                }
            ]
        ),
        "sandbox_no_error": sandbox["sandbox"].get("error") == "",
        "combined_real_toolagent_runtime": (
            combined_runtime.get("ok") is True
        ),
        "notebook_under_1mb": notebook_path.stat().st_size < 1_000_000,
        "no_submission_call": (
            "competition_submit" not in notebook_path.read_text(
                encoding="utf-8"
            )
        ),
    }
    try:
        _compile_cell(module_source)
    except Exception:
        checks["module_compiles"] = False
    try:
        _compile_cell(activation_source)
    except Exception:
        checks["activation_compiles"] = False
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "notebook_sha256": _sha256(notebook_path),
        "metadata_sha256": _sha256(metadata_path),
        "module_sha256": hashlib.sha256(
            module_source.encode("utf-8")
        ).hexdigest(),
        "helper_contract": helper,
        "sandbox_contract": sandbox,
        "combined_runtime_audit": combined_runtime.get("checks", {}),
        "changed_cells": changed,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
    }
    (output_dir / "validation.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    report = validate()
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
