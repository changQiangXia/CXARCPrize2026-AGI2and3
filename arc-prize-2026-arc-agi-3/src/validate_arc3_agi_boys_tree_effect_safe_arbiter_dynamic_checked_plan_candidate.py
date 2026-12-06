"""Validate trigger-scoped checked-plan helper candidate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from src.build_arc3_agi_boys_tree_effect_safe_arbiter_dynamic_checked_plan_candidate import (
    ACTIVATION_CELL_INDEX,
    BASE_NOTEBOOK,
    BASE_NOTEBOOK_SHA256,
    KERNEL_ID,
    KERNEL_TITLE,
    MODULE_CELL_INDEX,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    build_metadata,
    build_module_source,
    build_notebook,
)
from src.validate_arc3_agi_boys_tree_effect_safe_arbiter_checked_plan_helper_candidate import (
    _restore_helper_contract,
    _sandbox_helper_contract,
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


def validate(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    base = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    project_root = output_dir.parents[1]
    runtime = json.loads(
        (
            project_root
            / "research"
            / "ARC3_SAFE_ARBITER_DYNAMIC_CHECKED_PLAN_RUNTIME.json"
        ).read_text(encoding="utf-8")
    )
    expected_notebook = build_notebook()
    expected_metadata = build_metadata()
    module_source = _source(notebook["cells"][MODULE_CELL_INDEX])
    activation_source = _source(
        notebook["cells"][ACTIVATION_CELL_INDEX]
    )
    changed = [
        index
        for index, (candidate_cell, base_cell) in enumerate(
            zip(notebook["cells"], base["cells"])
        )
        if _source(candidate_cell) != _source(base_cell)
    ]
    restore = _restore_helper_contract()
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
        "safe_arbiter_preserved": (
            "install_safe_arbiter(_sys_agent)" in activation_source
        ),
        "dynamic_helper_installed": (
            "install_checked_plan_dynamic(_sys_agent)"
            in activation_source
        ),
        "module_has_dynamic_installer": (
            "def install_checked_plan_dynamic("
            in module_source
        ),
        "module_has_helper_definition": (
            "def checked_plan(actions, expectations, observe, "
            "max_steps=64)" in module_source
        ),
        "guidance_is_trigger_scoped": (
            'guidance_mode": "tree_trigger_only"'
            in json.dumps(
                json.loads(
                    (
                        output_dir / "candidate_manifest.json"
                    ).read_text(encoding="utf-8")
                )
            )
        ),
        "global_step_hint_absent": (
            "ARC3_STEP_VERIFICATION_HINT"
            not in notebook_path.read_text(encoding="utf-8")
        ),
        "module_compiles": True,
        "activation_compiles": True,
        "module_matches_builder": module_source
        == build_module_source(),
        "retained_restore_kept": restore["kept"] == ["checked_plan"],
        "retained_restore_no_rejections": restore["rejected"] == [],
        "real_sandbox_verified": (
            sandbox["sandbox"].get("result", {}).get("status")
            == "verified"
        ),
        "combined_runtime_audit": runtime.get("ok") is True,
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
