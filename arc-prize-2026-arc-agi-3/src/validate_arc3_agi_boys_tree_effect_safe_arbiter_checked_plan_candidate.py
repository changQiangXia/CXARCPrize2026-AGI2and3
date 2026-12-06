"""Validate the safe-arbiter checked-plan shadow challenger."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from src.build_arc3_agi_boys_tree_effect_safe_arbiter_checked_plan_candidate import (
    BASE_NOTEBOOK,
    BASE_NOTEBOOK_SHA256,
    KERNEL_ID,
    KERNEL_TITLE,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    SETUP_CELL_INDEX,
    build_metadata,
    build_notebook,
)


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


def _render_has_step_verification(enabled: bool) -> bool:
    environment = dict(os.environ)
    environment["PYTHONPATH"] = os.pathsep.join(
        [
            str(HARNESS_ROOT),
            environment.get("PYTHONPATH", ""),
        ]
    )
    environment["ARC3_STEP_VERIFICATION_HINT"] = "1" if enabled else "0"
    code = r'''
import json
import inference.agent.tool_agent as host
prompt = host._build_system_prompt(tool_output_tokens=3072)
needle = "During a multi-action plan, verify important effects"
print(json.dumps({"present": needle in prompt, "chars": len(prompt)}))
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
    return bool(
        json.loads(
            [
                line
                for line in completed.stdout.splitlines()
                if line.strip()
            ][-1]
        )["present"]
    )


def validate(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    base = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    expected_notebook = build_notebook()
    expected_metadata = build_metadata()
    setup = _source(notebook["cells"][SETUP_CELL_INDEX])
    changed = [
        index
        for index, (candidate_cell, base_cell) in enumerate(
            zip(notebook["cells"], base["cells"])
        )
        if _source(candidate_cell) != _source(base_cell)
    ]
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
        "only_title_and_setup_changed": changed == [0, SETUP_CELL_INDEX],
        "step_verification_enabled_once": (
            setup.count("'ARC3_STEP_VERIFICATION_HINT': '1'") == 1
        ),
        "safe_arbiter_preserved": (
            "install_safe_arbiter(_sys_agent)"
            in _source(notebook["cells"][41])
        ),
        "notebook_under_1mb": notebook_path.stat().st_size < 1_000_000,
        "no_submission_call": (
            "competition_submit" not in notebook_path.read_text(
                encoding="utf-8"
            )
        ),
        "render_disabled_absent": not _render_has_step_verification(False),
        "render_enabled_present": _render_has_step_verification(True),
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "notebook_sha256": _sha256(notebook_path),
        "metadata_sha256": _sha256(metadata_path),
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
