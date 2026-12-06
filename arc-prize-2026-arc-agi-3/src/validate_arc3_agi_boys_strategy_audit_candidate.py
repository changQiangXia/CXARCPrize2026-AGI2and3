"""Static and host-runtime validation for the strategy-audit candidate."""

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
CANDIDATE = ROOT / "kaggle_kernels" / "arc3_agi_boys_strategy_audit"
CONTROL = ROOT / "kaggle_kernels" / "arc3_agi_boys_public_control"
NOTEBOOK = CANDIDATE / "arc3_agi_boys_strategy_audit.ipynb"
CONTROL_NOTEBOOK = CONTROL / "arc3_agi_boys_public_control.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
MODULE = ROOT / "src" / "arc3_strategy_audit.py"
INSERTION_INDEX = 39
OUTPUT = ROOT / "research" / "ARC3_AGI_BOYS_STRATEGY_AUDIT_VALIDATION.json"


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
        source(cell)
        for cell in notebook["cells"]
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_strategy_audit.py"
        )
    ]
    embedded = module_cells[0].split("\n", 1)[1] if module_cells else ""
    activation = "\n".join(
        source(cell)
        for cell in notebook["cells"]
        if "ARC3_STRATEGY_AUDIT_STATUS" in source(cell)
    )
    all_source = "\n".join(source(cell) for cell in notebook["cells"])
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.audit_arc3_agi_boys_strategy_audit_host_runtime",
        ],
        cwd=ROOT,
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    host_runtime = (
        json.loads(completed.stdout)
        if completed.returncode == 0
        else {"ok": False, "stderr": completed.stderr[-1000:]}
    )
    checks = {
        "notebook_json": isinstance(notebook.get("cells"), list),
        "notebook_under_1mb": NOTEBOOK.stat().st_size < 1_000_000,
        "exact_cell_count": (
            len(notebook["cells"]) == len(control["cells"]) + 3
        ),
        "control_head_exact": all(
            source(notebook["cells"][index])
            == source(control["cells"][index])
            for index in range(1, INSERTION_INDEX)
        ),
        "control_tail_exact": all(
            source(notebook["cells"][INSERTION_INDEX + 3 + offset])
            == source(control["cells"][index])
            for offset, index in enumerate(
                range(INSERTION_INDEX, len(control["cells"]))
            )
        ),
        "inserted_markdown_first": (
            notebook["cells"][INSERTION_INDEX]["cell_type"] == "markdown"
        ),
        "exactly_one_module_cell": len(module_cells) == 1,
        "embedded_module_hash_exact": (
            hashlib.sha256(embedded.encode("utf-8")).hexdigest()
            == sha256(MODULE)
        ),
        "exactly_one_activation": (
            sum(
                'print("ARC3_STRATEGY_AUDIT_STATUS"' in source(cell)
                for cell in notebook["cells"]
            )
            == 1
        ),
        "fraction_exact": "fraction=0.25" in activation,
        "read_only_prompt": (
            "The prompt never executes actions" in embedded
            and "never selects or executes actions"
            in " ".join(source(cell) for cell in notebook["cells"])
        ),
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "private_kernel": metadata.get("is_private") is True,
        "competition_attached": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "public_source_bundle_attached": (
            "dfranzen/taaf-kaggle-source-bundle-copy"
            in (metadata.get("dataset_sources") or [])
        ),
        "rtx_pro_6000": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "local_authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
        "no_submission_call": all(
            token not in all_source
            for token in (
                "kaggle competitions submit",
                "competition_submit(",
                "/api/v1/competitions/submissions",
            )
        ),
        "no_credentials_embedded": all(
            token not in all_source
            for token in (
                "KAGGLE_API_TOKEN=",
                "KAGGLE_KEY=",
                "BEGIN RSA PRIVATE KEY",
                "BEGIN OPENSSH PRIVATE KEY",
            )
        ),
        "agi_boys_host_runtime_audit": host_runtime.get("ok") is True,
        "agi_boys_host_runtime_injected": (
            host_runtime.get("checks", {}).get("first_injected") is True
        ),
        "agi_boys_host_runtime_level_reset": (
            host_runtime.get("checks", {}).get(
                "level_reset_not_injected"
            )
            is True
        ),
        "agi_boys_host_runtime_fail_open": (
            host_runtime.get("checks", {}).get("missing_fail_open") is True
        ),
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "notebook_sha256": sha256(NOTEBOOK),
        "module_sha256": sha256(MODULE),
        "checks": checks,
        "ok": all(checks.values()),
        "host_runtime_audit": host_runtime,
        "claim_boundary": (
            "Local static and real-host prompt evidence only. The AGI Boys "
            "v83 score is lineage evidence, not a score claim for this "
            "treatment. Remote dev is not authorized."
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
