"""Static validation for the H87 Qwen action-advisor candidate."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "kaggle_kernels" / "arc3_qwen_action_advisor"
CONTROL = ROOT / "kaggle_kernels" / "arc3_adaptive_toolkit_click_guard"
NOTEBOOK = CANDIDATE / "arc3_qwen_action_advisor.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MODULE = ROOT / "src" / "arc3_qwen_action_advisor.py"
AUDIT = ROOT / "research" / "ARC3_QWEN_ADVISOR_RUNTIME.json"
OUTPUT = ROOT / "research" / "ARC3_QWEN_ADVISOR_VALIDATION.json"


def source(cell: dict) -> str:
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
    module_cells = [
        source(cell)
        for cell in notebook["cells"]
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_qwen_action_advisor.py"
        )
    ]
    embedded_module = (
        module_cells[0].split("\n", 1)[1] if module_cells else ""
    )
    activation = "\n".join(
        source(cell)
        for cell in notebook["cells"]
        if "ARC3_QWEN_ACTION_ADVISOR_STATUS" in source(cell)
    )
    control_prefix_equal = all(
        source(notebook["cells"][index]) == source(control["cells"][index])
        for index in range(1, 25)
    )
    completed = subprocess.run(
        [sys.executable, "-m", "src.audit_arc3_qwen_advisor_runtime"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    runtime_audit = (
        json.loads(completed.stdout)
        if completed.returncode == 0
        else {"ok": False, "stderr": completed.stderr[-1000:]}
    )
    checks = {
        "notebook_json": isinstance(notebook.get("cells"), list),
        "notebook_under_1mb": NOTEBOOK.stat().st_size < 1_000_000,
        "control_cells_1_to_24_exact": control_prefix_equal,
        "exactly_one_module_cell": len(module_cells) == 1,
        "embedded_module_hash_exact": (
            hashlib.sha256(embedded_module.encode("utf-8")).hexdigest()
            == sha256(MODULE)
        ),
        "dataset_source_attached": (
            "intoxicatinglips/arc3-qwen3-1-7b-action-advisor-v1"
            in metadata.get("dataset_sources", [])
        ),
        "dependency_dataset_attached": (
            "intoxicatinglips/arc3-qwen-advisor-deps-v1"
            in metadata.get("dataset_sources", [])
        ),
        "advisor_cpu_isolated": (
            'device="cpu"' in activation
            and "cpu_threads=4" in activation
        ),
        "advisor_selective_gate": (
            "min_margin=0.5" in activation
            and "max_calls_per_game=6" in activation
            and "max_calls_per_level=2" in activation
        ),
        "advisor_gpu_pool_untouched": (
            'MEMFRAC=0.96' in source(notebook["cells"][16])
        ),
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "rtx_pro_6000": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "advisor_runtime_audit": runtime_audit.get("ok") is True,
        "advisor_fail_open": (
            runtime_audit.get("checks", {}).get("fail_open") is True
        ),
        "advisor_injection_exact": (
            runtime_audit.get("checks", {}).get("action_exact") is True
        ),
        "advisor_novel_not_injected": (
            runtime_audit.get("checks", {}).get("novel_not_injected") is True
        ),
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "notebook_sha256": sha256(NOTEBOOK),
        "notebook_bytes": NOTEBOOK.stat().st_size,
        "module_sha256": sha256(MODULE),
        "checks": checks,
        "ok": all(checks.values()),
        "runtime_audit": runtime_audit,
        "claim_boundary": (
            "Static package, prompt-wrapper, and fixed-model smoke evidence "
            "only. Remote dev and scoring remain separate gates."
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
