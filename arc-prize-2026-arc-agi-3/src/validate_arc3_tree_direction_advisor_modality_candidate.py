"""Validate the memory-tree modality-gated fallback candidate."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "kaggle_kernels" / "arc3_tree_direction_advisor_modality"
CONTROL = ROOT / "kaggle_kernels" / "arc3_tree_direction_advisor"
NOTEBOOK = CANDIDATE / "arc3_tree_direction_advisor_modality.ipynb"
CONTROL_NOTEBOOK = CONTROL / "arc3_tree_direction_advisor.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
MODULE = ROOT / "src" / "arc3_tree_direction_advisor_modality.py"
MODEL = ROOT / "models" / "arc3_counterfactual_direction_effect_trees_v4.json"
OUTPUT = (
    ROOT
    / "research"
    / "ARC3_TREE_DIRECTION_ADVISOR_MODALITY_VALIDATION.json"
)


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    module_cells = [
        i
        for i, cell in enumerate(notebook["cells"])
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_tree_direction_advisor.py"
        )
    ]
    activation_cells = [
        i
        for i, cell in enumerate(notebook["cells"])
        if "ARC3_TREE_DIRECTION_ADVISOR_STATUS" in source(cell)
    ]
    embedded = (
        source(notebook["cells"][module_cells[0]]).split("\n", 1)[1]
        if len(module_cells) == 1
        else ""
    )
    activation = (
        source(notebook["cells"][activation_cells[0]])
        if len(activation_cells) == 1
        else ""
    )
    differences = [
        i
        for i, cell in enumerate(notebook["cells"])
        if source(cell) != source(control["cells"][i])
    ]
    module_text = MODULE.read_text(encoding="utf-8")
    environment = {
        **os.environ,
        "ARC3_TREE_ADVISOR_MODULE_PATH": str(MODULE),
    }
    completed = subprocess.run(
        [sys.executable, "-m", "src.audit_arc3_tree_direction_advisor_runtime"],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    runtime = (
        json.loads(completed.stdout)
        if completed.returncode == 0
        else {"ok": False, "stderr": completed.stderr[-1000:]}
    )
    checks = {
        "notebook_json": isinstance(notebook.get("cells"), list),
        "notebook_under_1mb": NOTEBOOK.stat().st_size < 1_000_000,
        "cell_count_unchanged": len(notebook["cells"]) == len(control["cells"]),
        "exactly_one_module": len(module_cells) == 1,
        "exactly_one_activation": len(activation_cells) == 1,
        "only_title_module_activation_changed": set(differences)
        == {0, module_cells[0] if module_cells else -1, activation_cells[0] if activation_cells else -2},
        "embedded_module_hash_exact": (
            hashlib.sha256(embedded.encode("utf-8")).hexdigest()
            == sha256(MODULE)
        ),
        "mouse_gate_enabled": "skip_mouse_repeat=True" in activation,
        "non_space_reorder_enabled": "prefer_non_space_second=True" in activation,
        "tree_dataset_attached": (
            "intoxicatinglips/arc3-counterfactual-direction-trees-v1"
            in metadata.get("dataset_sources", [])
        ),
        "tree_model_mounted_by_name": (
            "arc3_counterfactual_direction_effect_trees_v4.json" in activation
        ),
        "model_file_present": MODEL.is_file(),
        "pure_numpy": all(
            token not in module_text
            for token in ("import torch", "import transformers", "import sklearn")
        ),
        "private_kernel": metadata.get("is_private") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "rtx_pro_6000": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "validator_authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
        "runtime_audit": runtime.get("ok") is True,
        "runtime_top2": runtime.get("checks", {}).get("top2_exact") is True,
        "runtime_fail_open": runtime.get("checks", {}).get("fail_open") is True,
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "notebook_sha256": sha256(NOTEBOOK),
        "module_sha256": sha256(MODULE),
        "model_sha256": sha256(MODEL),
        "changed_cells": differences,
        "checks": checks,
        "ok": all(checks.values()),
        "runtime_audit": runtime,
        "claim_boundary": (
            "Local package validation only. This fallback preserves the "
            "memory-tree candidate set and adds ordering/modality controls."
        ),
    }
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
