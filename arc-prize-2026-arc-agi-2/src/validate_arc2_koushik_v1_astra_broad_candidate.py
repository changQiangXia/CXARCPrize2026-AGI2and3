"""Validate the shadow Astra candidate without the mask prefilter."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
NARROW = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_expert"
)
NARROW_NOTEBOOK = NARROW / "candidate_arc2_koushik_v1_astra_expert.ipynb"
CANDIDATE = ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_broad"
NOTEBOOK = CANDIDATE / "candidate_arc2_koushik_v1_astra_broad.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
OUTPUT = (
    ROOT / "research" / "ARC2_KOUSHI_V1_ASTRA_BROAD_VALIDATION.json"
)
EXPERT_MODULES = (
    "arc2_d4_tools.py",
    "candidate_solver.py",
    "astra_bridge.py",
)


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def embedded(notebook: dict[str, Any]) -> dict[str, str]:
    output = {}
    for cell in notebook["cells"]:
        text = source(cell)
        if not text.startswith("%%writefile "):
            continue
        header, _, body = text.partition("\n")
        output[header.split(maxsplit=1)[1].strip()] = body
    return output


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    narrow = json.loads(NARROW_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    modules = embedded(notebook)
    all_text = "\n".join(source(cell) for cell in notebook["cells"])
    changed = [
        index
        for index, cell in enumerate(notebook["cells"])
        if source(cell) != source(narrow["cells"][index])
    ]
    checks = {
        "notebook_json": isinstance(notebook.get("cells"), list),
        "cell_count_unchanged": len(notebook["cells"]) == len(narrow["cells"]),
        "only_bridge_cell_changed": len(changed) == 1
        and source(notebook["cells"][changed[0]]).startswith(
            "%%writefile astra_bridge.py"
        ),
        "all_expert_modules_present": all(
            name in modules for name in EXPERT_MODULES
        ),
        "expert_modules_compile": True,
        "prefilter_disabled_marker": (
            "Shadow comparison: retain LOO/uniqueness/confidence checks"
            in modules["astra_bridge.py"]
            and "colors=None" in modules["astra_bridge.py"]
        ),
        "confidence_gate_preserved": (
            "best < 50 or best < 3*mask_area or best < 4*max(1,next_best)"
            in modules["astra_bridge.py"]
        ),
        "loo_preserved": "LOO fold" in modules["astra_bridge.py"],
        "unique_model_preserved": (
            "multiple fitted models" in modules["astra_bridge.py"]
            and "multiple outputs" in modules["astra_bridge.py"]
        ),
        "attempt1_frozen_guard": (
            'after["attempt_1"] == before["attempt_1"]' in all_text
        ),
        "expert_fail_open": (
            "Astra expert fail-open" in all_text
            and "submission = baseline_submission" in all_text
        ),
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "private": metadata.get("is_private") is True,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
        "manifest_control_hash_exact": (
            manifest["control"]["notebook_sha256"]
            == sha(NARROW_NOTEBOOK)
        ),
    }
    try:
        for name in EXPERT_MODULES:
            compile(modules[name], f"<{name}>", "exec")
    except SyntaxError:
        checks["expert_modules_compile"] = False
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "changed_cells": changed,
        "checks": checks,
        "ok": all(checks.values()),
        "notebook_sha256": sha(NOTEBOOK),
        "narrow_notebook_sha256": sha(NARROW_NOTEBOOK),
        "claim_boundary": (
            "Shadow package validation only. Public evaluation gains are "
            "unchanged; broad prefilter candidate is unproven on hidden tasks."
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
