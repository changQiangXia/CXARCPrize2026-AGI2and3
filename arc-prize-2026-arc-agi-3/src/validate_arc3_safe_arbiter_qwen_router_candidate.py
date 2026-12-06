"""Validate the safe-arbiter plus Qwen low-confidence router."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from src.build_arc3_safe_arbiter_qwen_router_candidate import (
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
    module_cells = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith(
            "%%writefile /kaggle/arc3_qwen_action_advisor.py"
        )
    ]
    activation_cells = [
        index
        for index, cell in enumerate(notebook["cells"])
        if "ARC3_TREE_DIRECTION_ADVISOR_STATUS" in _source(cell)
    ]
    module_source = (
        _source(notebook["cells"][module_cells[0]]).split("\n", 1)[1]
        if len(module_cells) == 1
        else ""
    )
    activation = (
        _source(notebook["cells"][activation_cells[0]])
        if len(activation_cells) == 1
        else ""
    )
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
        "cell_count_plus_one": (
            len(notebook["cells"]) == len(base["cells"]) + 1
        ),
        "one_qwen_module_cell": len(module_cells) == 1,
        "qwen_module_before_activation": (
            len(module_cells) == 1
            and len(activation_cells) == 1
            and module_cells[0] + 1 == activation_cells[0]
        ),
        "qwen_source_exact": (
            module_source
            == ADVISOR_SOURCE.read_text(encoding="utf-8")
        ),
        "safe_arbiter_before_qwen": (
            activation.index("install_safe_arbiter(_sys_agent)")
            < activation.index("_qwen_advisor.install(")
        ),
        "tree_skip_025": "tree_skip_margin=0.25," in activation,
        "single_control_skip": (
            "skip_single_control=True," in activation
        ),
        "qwen_margin_03": "min_margin=0.3," in activation,
        "qwen_budget_three": "max_calls_per_game=3," in activation,
        "qwen_evidence_veto": (
            '"noop", "game_over"' in module_source
        ),
        "per_game_cache": (
            "[game, level, board_text, last_action, evidence]"
            in module_source
        ),
        "qwen_model_attached": (
            "intoxicatinglips/arc3-qwen3-1-7b-action-advisor-v1"
            in (metadata.get("dataset_sources") or [])
        ),
        "qwen_deps_attached": (
            "intoxicatinglips/arc3-qwen-advisor-deps-v1"
            in (metadata.get("dataset_sources") or [])
        ),
        "tree_dataset_attached": (
            "intoxicatinglips/arc3-counterfactual-direction-trees-v1"
            in (metadata.get("dataset_sources") or [])
        ),
        "no_submission_call": (
            "competition_submit" not in notebook_path.read_text(
                encoding="utf-8"
            )
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "notebook_sha256": _sha256(notebook_path),
        "metadata_sha256": _sha256(metadata_path),
        "advisor_source_sha256": _sha256(ADVISOR_SOURCE),
        "qwen_module_cell": module_cells,
        "activation_cell": activation_cells,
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
