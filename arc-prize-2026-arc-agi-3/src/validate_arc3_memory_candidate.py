"""Validate the generated exact-base solved-level-memory candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANDIDATE = ROOT / "kaggle_kernels" / "candidate_duck_memory"
MEMORY_MODULE = ROOT / "src" / "solved_level_memory.py"
BASE_NOTEBOOK = (
    ROOT
    / "research"
    / "public_arc3"
    / "dfranzen"
    / "v001__scriptVersionId-354090904"
    / "source.ipynb"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def validate(candidate: Path) -> dict:
    candidate = candidate.resolve()
    notebook_path = candidate / "candidate_duck_memory.ipynb"
    metadata_path = candidate / "kernel-metadata.json"
    manifest_path = candidate / "candidate_manifest.json"
    required = [notebook_path, metadata_path, manifest_path]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("missing candidate files: " + ", ".join(missing))
    notebook = json.loads(notebook_path.read_text())
    metadata = json.loads(metadata_path.read_text())
    manifest = json.loads(manifest_path.read_text())
    cells = notebook.get("cells", [])
    all_source = "\n".join(source(cell) for cell in cells)
    module_cells = [
        source(cell)
        for cell in cells
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_solved_level_memory.py\n"
        )
    ]
    module_matches = (
        len(module_cells) == 1
        and module_cells[0].split("\n", 1)[1]
        == MEMORY_MODULE.read_text()
    )
    base = json.loads(BASE_NOTEBOOK.read_text())
    stripped_cells = [
        cell
        for cell in cells
        if not source(cell).startswith("# ARC3 Franzen Memory Candidate")
        and not source(cell).startswith(
            "%%writefile /kaggle/arc3_solved_level_memory.py\n"
        )
        and not source(cell).startswith("# Enable solved-level memory")
    ]
    changed_pairs = [
        (source(before), source(after))
        for before, after in zip(base["cells"], stripped_cells)
        if source(before) != source(after)
    ]
    expected_startup = (
        "SERVER_STARTUP_TIMEOUT = int("
        'os.getenv("ARC3_SERVER_STARTUP_TIMEOUT_S", "3300"))'
    )
    infrastructure_hardening_only = (
        len(base["cells"]) == len(stripped_cells)
        and len(changed_pairs) == 2
        and any("SERVER_STARTUP_TIMEOUT = 12 * 60" in before for before, _ in changed_pairs)
        and any(before.startswith("# Paste this entire file") for before, _ in changed_pairs)
        and any(
            after.replace(
                expected_startup,
                "SERVER_STARTUP_TIMEOUT = 12 * 60",
            )
            == before
            for before, after in changed_pairs
            if "SERVER_STARTUP_TIMEOUT = 12 * 60" in before
        )
        and any(
            all(
                marker in after
                for marker in (
                    "remove system sitecustomize",
                    'env["PYTHONPATH"] = str(clean_py_dir)',
                    "/usr/local/nvidia/lib64:/usr/lib/x86_64-linux-gnu:",
                    '"stub" not in str(path).lower()',
                )
            )
            for before, after in changed_pairs
            if before.startswith("# Paste this entire file")
        )
    )
    checks = {
        "private_kernel": metadata.get("is_private") is True,
        "internet_disabled": metadata.get("enable_internet") is False,
        "gpu_enabled": metadata.get("enable_gpu") is True,
        "rtx_pro_6000": metadata.get("machine_shape") == "NvidiaRtxPro6000",
        "correct_competition": metadata.get("competition_sources")
        == ["arc-prize-2026-arc-agi-3"],
        "correct_code_file": metadata.get("code_file")
        == "candidate_duck_memory.ipynb",
        "no_competition_submit_call": not re.search(
            r"competitions?\s+submit|kaggle\s+competitions",
            all_source,
            re.IGNORECASE,
        ),
        "no_dprime_override": "replace the slot priority" not in all_source,
        "no_stagnation_patch": "stagnation_batch_guard.patch"
        not in all_source,
        "memory_module_embedded_exactly": module_matches,
        "memory_activation_present": (
            "install_solved_level_memory(" in all_source
            and "SOLVED_LEVEL_MEMORY_STATUS" in all_source
        ),
        "memory_control_switch": 'ARC3_SOLVED_LEVEL_MEMORY", "1"'
        in all_source,
        "fail_open_default": 'ARC3_SLM_STRICT", "0"' in all_source,
        "memory_status_artifact": (
            "/kaggle/working/solved_level_memory_status.json"
            in all_source
        ),
        "active_streams_10": "'ARC3_MAX_ACTIVE_STREAMS': 10"
        in all_source,
        "infrastructure_hardening_only": infrastructure_hardening_only,
        "base_source_pinned": manifest.get("base", {}).get(
            "source_sha256"
        )
        == sha256(BASE_NOTEBOOK),
        "memory_source_hash_matches": manifest.get("files", {})
        .get("memory_module", {})
        .get("sha256")
        == sha256(MEMORY_MODULE),
        "notebook_hash_matches": manifest.get("files", {})
        .get("notebook", {})
        .get("sha256")
        == sha256(notebook_path),
        "no_credentials": not re.search(
            r"(?:KAGGLE_KEY|KAGGLE_API_TOKEN|api[_-]?key)"
            r"\s*[:=]\s*['\"][^'\"]+['\"]",
            all_source,
            re.IGNORECASE,
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate),
        "base": manifest.get("base"),
        "mechanism": manifest.get("mechanism"),
        "control_switch": manifest.get("control_switch"),
        "candidate_switch": manifest.get("candidate_switch"),
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "memory_module": {
                "path": str(MEMORY_MODULE),
                "sha256": sha256(MEMORY_MODULE),
            },
        },
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_local_ab": not failed,
        "ready_for_remote_dev": False,
        "remote_dev_blocker": (
            "Exact RTX PRO 6000 integration and at least one matched "
            "base/memory control pair have not been run."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=DEFAULT_CANDIDATE)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = validate(args.candidate)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
