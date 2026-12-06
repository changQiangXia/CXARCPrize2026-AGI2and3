"""Validate original memory-v3 plus startup hardening only."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    NOTEBOOK_NAME,
    ORIGINAL_CANDIDATE,
    ORIGINAL_NOTEBOOK_SHA256,
    OUTPUT_DIR,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_MEMORY_V3_STARTUP_HARDENED_VALIDATION.json"
)


def _compile_text(text: str) -> str | None:
    if any(
        line.lstrip().startswith(("!", "%"))
        for line in text.splitlines()
        if line.strip()
    ):
        return None
    try:
        compile(
            text,
            "<notebook-cell>",
            "exec",
            flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT,
        )
    except SyntaxError as exc:
        return str(exc)
    return None


def validate(
    candidate_dir: Path = OUTPUT_DIR,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    readme_path = candidate_dir / "README.md"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    original_notebook = json.loads(
        ORIGINAL_CANDIDATE.read_text(encoding="utf-8")
    )
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    candidate_sources = [source(cell) for cell in notebook["cells"]]
    original_sources = [source(cell) for cell in original_notebook["cells"]]
    text = "\n".join(candidate_sources)

    shifted_diffs = [
        index
        for index, original in enumerate(original_sources)
        if candidate_sources[index + 1] != original
    ] if len(candidate_sources) == len(original_sources) + 1 else []
    allowed = {5, 7, 14, 18, 23}
    disallowed = sorted(set(shifted_diffs) - allowed)

    original_memory = _memory_source(original_notebook)
    candidate_memory = _memory_source(notebook)
    original_patch_hash = _extract_uncompressed_writefile_hash(
        original_notebook,
        "/kaggle/harness-changes.patch",
    )
    candidate_patch_hash = _extract_uncompressed_writefile_hash(
        notebook,
        "/kaggle/harness-changes.patch",
    )
    policy_equal = _policy_spans(original_notebook) == _policy_spans(notebook)

    setup_span = _policy_spans(notebook).get("setup_env", "")
    forbidden_policy_keys = (
        "ARC3_EPISODIC_MEMORY",
        "ARC3_EVIDENCE_LOOP",
        "ARC3_ADAPTIVE_CONTEXT_BUDGET",
        "ARC3_SLM_ACTION_PRIOR",
        "ARC3_HYPOTHESIS_PROBE",
        "ARC3_PREDICTION_GATE",
        "ARC3_GOAL_PREDICATE_VERIFIER",
        "ARC3_PHASE_FAILURE_GUARD",
        "ARC3_TOOL_RISK_CONTROL",
    )
    forbidden_present = [
        key for key in forbidden_policy_keys if key in setup_span
    ]
    compile_errors = []
    for index, (cell, cell_text) in enumerate(
        zip(notebook["cells"], candidate_sources)
    ):
        if cell.get("cell_type") != "code":
            continue
        error = _compile_text(cell_text)
        if error:
            compile_errors.append(f"cell {index}: {error}")
    try:
        nbformat.validate(nbformat.from_dict(notebook))
        nbformat_valid = True
    except Exception:
        nbformat_valid = False

    checks = {
        "original_scored_notebook_hash_unchanged": (
            sha256(ORIGINAL_CANDIDATE) == ORIGINAL_NOTEBOOK_SHA256
        ),
        "candidate_adds_one_title_cell": (
            len(candidate_sources) == len(original_sources) + 1
        ),
        "only_startup_cells_changed": not disallowed,
        "solved_memory_byte_exact": original_memory == candidate_memory,
        "harness_patch_byte_exact": original_patch_hash == candidate_patch_hash,
        "gameplay_policy_env_exact": policy_equal,
        "no_optional_policy_keys": not forbidden_present,
        "nbformat_valid": nbformat_valid,
        "code_cells_compile": not compile_errors,
        "notebook_under_limit": notebook_path.stat().st_size < 1_000_000,
        "metadata_private": metadata.get("is_private") is True,
        "metadata_offline": metadata.get("enable_internet") is False,
        "metadata_rtx": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "metadata_byod_digest_pinned": str(
            metadata.get("docker_image", "")
        ).startswith("gcr.io/kaggle-private-byod/python@sha256:"),
        "startup_preflight_present": "STARTUP_PREFLIGHT_PATH" in text,
        "warmup_reset_retry_present": (
            "ARC3_WARMUP_RESET_ATTEMPTS" in text
            and "_startup_warmup_reset" in text
        ),
        "keepalive_present": (
            "ARC3_KEEPALIVE_SECONDS" in text
            and "_start_startup_keepalive" in text
        ),
        "gateway_retry_present": (
            "[GW] start retry installed" in text
            and "timeout_s: float = 3600.0" in text
        ),
        "game_list_retry_present": (
            "for _gw_attempt in range(1, 6):" in text
        ),
        "no_competition_submit_call": (
            "competitions submit" not in text
            and "competition_submit(" not in text
        ),
        "manifest_base_score": manifest["base"]["public_score"] == 30.23,
        "manifest_original_hash": manifest["base"]["notebook_sha256"]
        == ORIGINAL_NOTEBOOK_SHA256,
        "manifest_memory_hash": manifest["base"]["memory_module_sha256"]
        == hashlib.sha256(candidate_memory.encode("utf-8")).hexdigest(),
        "manifest_patch_hash": manifest["base"]["harness_patch_sha256"]
        == candidate_patch_hash,
        "manifest_notebook_hash": manifest["files"]["notebook"]["sha256"]
        == sha256(notebook_path),
        "manifest_metadata_hash": manifest["files"]["metadata"]["sha256"]
        == sha256(metadata_path),
        "manifest_readme_hash": manifest["files"]["readme"]["sha256"]
        == sha256(readme_path),
        "remote_authorization_false": all(
            value is False
            for value in manifest["authorization"].values()
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate_dir": str(candidate_dir),
        "original_notebook_sha256": ORIGINAL_NOTEBOOK_SHA256,
        "candidate_notebook_sha256": sha256(notebook_path),
        "candidate_notebook_bytes": notebook_path.stat().st_size,
        "memory_module_sha256": hashlib.sha256(
            candidate_memory.encode("utf-8")
        ).hexdigest(),
        "harness_patch_sha256": candidate_patch_hash,
        "changed_original_cells": shifted_diffs,
        "allowed_original_cells": sorted(allowed),
        "disallowed_original_cells": disallowed,
        "forbidden_policy_keys_present": forbidden_present,
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": not failed,
        "ready_to_push_without_approval": False,
        "confirmed_delta_vs_30_23": 0.0,
        "claim_boundary": (
            "Original memory-v3 gameplay policy plus startup hardening only. "
            "No remote dev or score exists for the hardened artifact."
        ),
    }
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.candidate_dir, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
