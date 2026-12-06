"""Static validation for the pure-NumPy tree direction advisor candidate."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "kaggle_kernels" / "arc3_tree_direction_advisor"
CONTROL = ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_click_guard"
NOTEBOOK = CANDIDATE / "arc3_tree_direction_advisor.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
MODULE = ROOT / "src" / "arc3_tree_direction_advisor.py"
MODEL = (
    ROOT
    / "models"
    / "arc3_counterfactual_direction_effect_trees_v4.json"
)
OUTPUT = ROOT / "research" / "ARC3_TREE_ADVISOR_VALIDATION.json"


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    control = json.loads(
        (CONTROL / "arc3_adaptive_toolkit_click_guard.ipynb").read_text(
            encoding="utf-8"
        )
    )
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    module_cells = [
        source(cell)
        for cell in notebook["cells"]
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_tree_direction_advisor.py"
        )
    ]
    embedded = module_cells[0].split("\n", 1)[1] if module_cells else ""
    activation = "\n".join(
        source(cell)
        for cell in notebook["cells"]
        if "ARC3_TREE_DIRECTION_ADVISOR_STATUS" in source(cell)
    )
    completed = subprocess.run(
        [sys.executable, "-m", "src.audit_arc3_tree_direction_advisor_runtime"],
        cwd=ROOT,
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
    module_text = MODULE.read_text(encoding="utf-8")
    checks = {
        "notebook_json": isinstance(notebook.get("cells"), list),
        "notebook_under_1mb": NOTEBOOK.stat().st_size < 1_000_000,
        "control_cells_1_to_24_exact": all(
            source(notebook["cells"][index])
            == source(control["cells"][index])
            for index in range(1, 25)
        ),
        "exactly_one_module_cell": len(module_cells) == 1,
        "embedded_module_hash_exact": (
            hashlib.sha256(embedded.encode("utf-8")).hexdigest()
            == sha256(MODULE)
        ),
        "tree_dataset_attached": (
            "intoxicatinglips/arc3-counterfactual-direction-trees-v1"
            in metadata.get("dataset_sources", [])
        ),
        "tree_model_mounted_by_name": (
            "arc3_counterfactual_direction_effect_trees_v4.json"
            in activation
        ),
        "model_file_present": MODEL.is_file(),
        "tree_margin_gate": "min_margin=0.04" in activation,
        "bounded_calls": (
            "max_calls_per_game=6" in activation
            and "max_calls_per_level=2" in activation
        ),
        "pure_numpy": all(
            token not in module_text
            for token in ("import torch", "import transformers", "import sklearn")
        ),
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "rtx_pro_6000": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "local_authorization_closed": all(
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
        "model_bytes": MODEL.stat().st_size,
        "checks": checks,
        "ok": all(checks.values()),
        "runtime_audit": runtime,
        "claim_boundary": (
            "Local package and ToolAgent wrapper evidence only. Model action "
            "quality is established by game-disjoint OOF and independent "
            "Skyfall validation. Remote dev is not authorized."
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
