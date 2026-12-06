"""Fail-closed validation for the truncated-reasoning retry nudge."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_adaptive_floor_length_nudge_candidate import (
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    PATCH_AFTER,
    PATCH_BEFORE,
    _source_patch_cell_source,
    build_notebook,
)
from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)
from src.validate_arc3_adaptive_floor_stable_restore_candidate import (
    _compile_payload,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_ADAPTIVE_FLOOR_LENGTH_NUDGE_VALIDATION.json"
)
PATCH_APPLICATION_INDEX = 6
TOOL_AGENT_SOURCE = (
    ROOT
    / "research/work/dprime-patched/ARC3-Inference/inference/agent/tool_agent.py"
)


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
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    expected = build_notebook()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    candidate_sources = [source(cell) for cell in notebook["cells"]]
    control_sources = [source(cell) for cell in control["cells"]]
    patch_matches = [
        index
        for index, text in enumerate(candidate_sources)
        if "ARC3_LENGTH_NUDGE_PATCH_APPLIED" in text
    ]
    patch_index = patch_matches[0] if len(patch_matches) == 1 else -1
    tool_agent_text = TOOL_AGENT_SOURCE.read_text(encoding="utf-8")
    compile_errors = []
    for index, (cell, text) in enumerate(
        zip(notebook["cells"], candidate_sources)
    ):
        if cell.get("cell_type") != "code":
            continue
        error = _compile_payload(text)
        if error:
            compile_errors.append(f"cell {index}: {error}")
    try:
        nbformat.validate(nbformat.from_dict(notebook))
        nbformat_valid = True
    except Exception:
        nbformat_valid = False
    checks = {
        "v1_control_hash_unchanged": (
            sha256(CONTROL_NOTEBOOK) == CONTROL_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "exactly_one_cell_added": (
            len(candidate_sources) == len(control_sources) + 1
        ),
        "patch_cell_unique": len(patch_matches) == 1,
        "patch_cell_after_harness_application": (
            patch_index == PATCH_APPLICATION_INDEX + 1
        ),
        "patch_cell_byte_exact": (
            patch_index >= 0
            and candidate_sources[patch_index] == _source_patch_cell_source()
        ),
        "cells_before_patch_exact": (
            candidate_sources[1:PATCH_APPLICATION_INDEX + 1]
            == control_sources[1:PATCH_APPLICATION_INDEX + 1]
        ),
        "cells_after_patch_exact": (
            candidate_sources[PATCH_APPLICATION_INDEX + 2 :]
            == control_sources[PATCH_APPLICATION_INDEX + 1 :]
        ),
        "patch_source_marker_unique": (
            tool_agent_text.count(PATCH_BEFORE) == 1
        ),
        "patch_adds_length_classification": (
            'str(result.finish_reason or "").strip() == "length"'
            in PATCH_AFTER
        ),
        "solved_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(control)
        ),
        "embedded_harness_patch_byte_exact": (
            _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            )
            == _extract_uncompressed_writefile_hash(
                control,
                "/kaggle/harness-changes.patch",
            )
        ),
        "gameplay_policy_env_exact": (
            _policy_spans(notebook) == _policy_spans(control)
        ),
        "code_cells_compile": not compile_errors,
        "nbformat_valid": nbformat_valid,
        "notebook_under_limit": notebook_path.stat().st_size < 1_000_000,
        "metadata_kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "metadata_private": metadata.get("is_private") is True,
        "metadata_offline": metadata.get("enable_internet") is False,
        "metadata_rtx": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "metadata_byod_digest_pinned": str(
            metadata.get("docker_image", "")
        ).startswith("gcr.io/kaggle-private-byod/python@sha256:"),
        "no_competition_submit_call": (
            "competitions submit"
            not in "\n".join(candidate_sources)
            and "competition_submit("
            not in "\n".join(candidate_sources)
        ),
        "manifest_control_hash": manifest["control"]["notebook_sha256"]
        == CONTROL_NOTEBOOK_SHA256,
        "manifest_treatment": (
            manifest["single_treatment"]["before"] == PATCH_BEFORE
            and manifest["single_treatment"]["after"] == PATCH_AFTER
        ),
        "manifest_truncation_evidence": (
            manifest["single_treatment"]["adaptive_length_no_tool_calls"] == 5
            and manifest["single_treatment"][
                "adaptive_total_output_limit_completion_tokens"
            ]
            == 61_440
            and manifest["single_treatment"][
                "adaptive_re86_length_no_tool_calls"
            ]
            == 2
            and manifest["single_treatment"]["per_response_completion_tokens"]
            == 12_288
        ),
        "manifest_notebook_hash": manifest["files"]["notebook"]["sha256"]
        == sha256(notebook_path),
        "manifest_metadata_hash": manifest["files"]["metadata"]["sha256"]
        == sha256(metadata_path),
        "manifest_readme_hash": manifest["files"]["readme"]["sha256"]
        == sha256(readme_path),
        "artifact_does_not_grant_remote_actions": all(
            value is False
            for value in manifest["authorization"].values()
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate_dir": str(candidate_dir),
        "control_notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        "candidate_notebook_sha256": sha256(notebook_path),
        "candidate_notebook_bytes": notebook_path.stat().st_size,
        "patch_cell_index": patch_index,
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": not failed,
        "confirmed_delta_vs_adaptive_floor_v1": 0.0,
        "claim_boundary": (
            "Static source and package validation only. No remote dev or score "
            "exists for the length-nudge candidate."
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
