"""Validate the safe-arbiter long-stall goal-reset challenger."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from src.build_arc3_agi_boys_safe_arbiter_goal_reset_candidate import (
    BASE_NOTEBOOK,
    BASE_NOTEBOOK_SHA256,
    HYPOTHESIS_PROBE_SOURCE,
    KERNEL_ID,
    KERNEL_TITLE,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    STATE_EVIDENCE_SOURCE,
    build_metadata,
    build_notebook,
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
    expected_notebook = build_notebook()
    expected_metadata = build_metadata()
    state_cells = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith(
            "%%writefile /kaggle/arc3_state_evidence.py"
        )
    ]
    probe_cells = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith(
            "%%writefile /kaggle/arc3_hypothesis_probe.py"
        )
    ]
    activation_cells = [
        index
        for index, cell in enumerate(notebook["cells"])
        if "ARC3_TREE_DIRECTION_ADVISOR_STATUS" in _source(cell)
    ]
    setup = _source(notebook["cells"][5])
    activation = (
        _source(notebook["cells"][activation_cells[0]])
        if activation_cells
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
        "competition_attached": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "tree_dataset_attached": (
            "intoxicatinglips/arc3-counterfactual-direction-trees-v1"
            in (metadata.get("dataset_sources") or [])
        ),
        "cell_count_plus_two": (
            len(notebook["cells"]) == len(base["cells"]) + 2
        ),
        "one_state_evidence_cell": len(state_cells) == 1,
        "one_hypothesis_probe_cell": len(probe_cells) == 1,
        "modules_adjacent_before_activation": (
            len(activation_cells) == 1
            and len(state_cells) == 1
            and len(probe_cells) == 1
            and state_cells[0] + 1 == probe_cells[0]
            and probe_cells[0] + 1 == activation_cells[0]
        ),
        "state_evidence_source_exact": (
            _source(notebook["cells"][state_cells[0]]).split("\n", 1)[1]
            == STATE_EVIDENCE_SOURCE.read_text(encoding="utf-8")
        ),
        "hypothesis_probe_source_exact": (
            _source(notebook["cells"][probe_cells[0]]).split("\n", 1)[1]
            == HYPOTHESIS_PROBE_SOURCE.read_text(encoding="utf-8")
        ),
        "probe_enabled_once": (
            setup.count("'ARC3_HYPOTHESIS_PROBE': '1'") == 1
        ),
        "threshold_120": (
            "'ARC3_HP_NO_PROGRESS_ACTIONS': '120'" in setup
        ),
        "adaptive_schedule_enabled": (
            "'ARC3_HP_ADAPTIVE_SCHEDULE': '1'" in setup
        ),
        "adaptive_early_60": (
            "'ARC3_HP_ADAPTIVE_EARLY_ACTIONS': '60'" in setup
        ),
        "adaptive_window_32": (
            "'ARC3_HP_ADAPTIVE_WINDOW': '32'" in setup
        ),
        "adaptive_entropy_045": (
            "'ARC3_HP_ADAPTIVE_MAX_ENTROPY': '0.45'" in setup
        ),
        "adaptive_bigram_070": (
            "'ARC3_HP_ADAPTIVE_MIN_BIGRAM_REPEAT': '0.70'" in setup
        ),
        "repeat_180": "'ARC3_HP_REPEAT_ACTIONS': '180'" in setup,
        "max_two_per_level": (
            "'ARC3_HP_MAX_PER_LEVEL': '2'" in setup
        ),
        "context_drain_disabled": (
            "'ARC3_HP_CONTEXT_DRAIN': '0'" in setup
        ),
        "new_level_disabled": (
            "'ARC3_HP_NEW_LEVEL': '0'" in setup
        ),
        "safe_arbiter_preserved": (
            "install_safe_arbiter(_sys_agent)" in activation
        ),
        "probe_installer_present": (
            "install_hypothesis_probe(" in activation
            and "_sys_agent.load_runtime_state" in activation
        ),
        "status_dir_present": (
            "/kaggle/working/hypothesis_probe_metrics" in activation
        ),
        "module_compiles": True,
        "activation_compiles": True,
        "notebook_under_1mb": notebook_path.stat().st_size < 1_000_000,
        "no_submission_call": (
            "competition_submit" not in notebook_path.read_text(
                encoding="utf-8"
            )
        ),
    }
    try:
        for index in (*state_cells, *probe_cells, *activation_cells):
            _compile_cell(_source(notebook["cells"][index]))
        checks["module_compiles"] = True
    except Exception:
        checks["module_compiles"] = False
    try:
        _compile_cell(activation)
    except Exception:
        checks["activation_compiles"] = False
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "notebook_sha256": _sha256(notebook_path),
        "metadata_sha256": _sha256(metadata_path),
        "state_evidence_cell": state_cells,
        "hypothesis_probe_cell": probe_cells,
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
