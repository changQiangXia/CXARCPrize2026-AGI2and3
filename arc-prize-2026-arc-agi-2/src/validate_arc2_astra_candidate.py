"""Static and local-evidence validation for the ARC2 Astra candidate."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "kaggle_kernels" / "candidate_arc2_astra_expert"
CONTROL = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive"
NOTEBOOK = CANDIDATE / "candidate_arc2_astra_expert.ipynb"
METADATA = CANDIDATE / "kernel-metadata.json"
MANIFEST = CANDIDATE / "candidate_manifest.json"
AUDIT = ROOT / "research" / "ARC2_ASTRA_LOCAL_AUDIT.json"
OUTPUT = ROOT / "research" / "ARC2_ASTRA_VALIDATION.json"


def source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    control = json.loads(
        (CONTROL / "candidate_nvarc_adaptive.ipynb").read_text(encoding="utf-8")
    )
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    cells = notebook["cells"]
    original_prefix = all(
        source(cells[index]) == source(control["cells"][index])
        for index in range(9)
    )
    original_suffix = all(
        source(cells[index + 3]) == source(control["cells"][index])
        for index in range(10, len(control["cells"]))
    )
    expert_names = {"arc2_d4_tools.py", "candidate_solver.py", "astra_bridge.py"}
    module_cells = {}
    for cell in cells:
        text = source(cell)
        if not text.startswith("%%writefile "):
            continue
        name = text.splitlines()[0].split(maxsplit=1)[1]
        if name in expert_names:
            module_cells[name] = text.split("\n", 1)[1]
    try:
        compile(source(cells[12]), "<arc2-finalizer>", "exec")
        final_compiles = True
    except SyntaxError:
        final_compiles = False
    all_text = "\n".join(source(cell) for cell in cells)
    checks = {
        "control_prefix_exact": original_prefix,
        "control_suffix_exact": original_suffix,
        "three_expert_modules": set(module_cells)
        == {"arc2_d4_tools.py", "candidate_solver.py", "astra_bridge.py"},
        "finalizer_compiles": final_compiles,
        "attempt1_frozen_guard": (
            'after["attempt_1"] == before["attempt_1"]' in all_text
        ),
        "expert_fail_open": "Astra expert fail-open" in all_text,
        "rerun_all_tasks": "set(data.keys)" in all_text,
        "dev_commit_scope": 'os.environ.get("ARC_COMMIT_TASKS"' in all_text,
        "private": metadata.get("is_private") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-2"],
        "no_direct_submit": (
            "competition_submit" not in all_text
            and "kaggle competitions submit" not in all_text
        ),
        "authorization_closed": all(
            value is False
            for value in manifest.get("authorization", {}).values()
        ),
        "local_audit_positive": audit.get("delta_task_units", 0) > 0,
        "local_audit_no_losses": audit.get("lost_outputs") == [],
        "local_audit_attempt1_safe": all(
            info.get("status") != "changed_attempt_1"
            for info in audit.get("diagnostics", {}).values()
        ),
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(CANDIDATE),
        "notebook_sha256": sha(NOTEBOOK),
        "metadata_sha256": sha(METADATA),
        "module_sha256": {
            name: hashlib.sha256(text.encode("utf-8")).hexdigest()
            for name, text in sorted(module_cells.items())
        },
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Local public-evaluation paired evidence and static package checks "
            "only. Remote dev and scoring are not authorized."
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
