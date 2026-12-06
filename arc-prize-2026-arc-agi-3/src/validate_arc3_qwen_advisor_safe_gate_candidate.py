"""Validate the per-game Qwen-advisor safe-gate candidate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from src.build_arc3_qwen_advisor_safe_gate_candidate import (
    ADVISOR_SOURCE,
    BASE_NOTEBOOK,
    BASE_NOTEBOOK_SHA256,
    KERNEL_ID,
    KERNEL_TITLE,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    build_metadata,
    build_notebook,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def validate(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    base = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    expected_notebook = build_notebook()
    expected_metadata = build_metadata()
    joined = notebook_path.read_text(encoding="utf-8")
    module_source = next(
        _source(cell).split("\n", 1)[1]
        for cell in notebook["cells"]
        if _source(cell).startswith(
            "%%writefile /kaggle/arc3_qwen_action_advisor.py"
        )
    )
    changed_cells = [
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
        "cell_count_preserved": (
            len(notebook["cells"]) == len(base["cells"])
        ),
        "only_title_module_activation_changed": changed_cells == [0, 26, 27],
        "advisor_source_exact": (
            module_source
            == ADVISOR_SOURCE.read_text(encoding="utf-8")
        ),
        "game_id_fix_present": (
            "GAME_ID_RE.search(path.name)" in module_source
        ),
        "cache_scoped_by_game": (
            "[game, level, board_text, last_action, evidence]"
            in module_source
        ),
        "single_control_bypass_present": (
            "valid_count > 1 and margin < min_margin"
            in module_source
        ),
        "evidence_noop_veto_present": (
            '"noop", "game_over"' in module_source
        ),
        "min_margin_03": "min_margin=0.3," in joined,
        "max_calls_three": "max_calls_per_game=3," in joined,
        "single_control_skip": (
            "skip_single_control=True," in joined
        ),
        "no_submission_call": "competition_submit" not in joined,
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "notebook_sha256": _sha256(notebook_path),
        "metadata_sha256": _sha256(metadata_path),
        "advisor_source_sha256": _sha256(ADVISOR_SOURCE),
        "changed_cells": changed_cells,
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
