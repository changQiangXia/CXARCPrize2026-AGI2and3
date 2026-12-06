"""Fail-closed validation for H81 adaptive planning toolkit composite."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_adaptive_toolkit_candidate import (
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    PUBLIC_NOTEBOOK,
    PUBLIC_NOTEBOOK_SHA256,
    RUNTIME_SOURCE_SHA256,
    TOOLS_SOURCE_SHA256,
    _activation_source,
    _public_sources,
    build_notebook,
)
from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    ORIGINAL_CANDIDATE,
    ORIGINAL_NOTEBOOK_SHA256,
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)
from src.validate_arc3_adaptive_floor_stable_restore_candidate import (
    _compile_payload,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_ADAPTIVE_TOOLKIT_VALIDATION.json"
DEFAULT_PLAN = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc3_scoring_prompt_vs_adaptive_toolkit_dev_1p.json"
)


def validate(
    candidate_dir: Path = OUTPUT_DIR,
    *,
    plan_path: Path = DEFAULT_PLAN,
    output: Path | None = None,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    readme_path = candidate_dir / "README.md"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    original = json.loads(ORIGINAL_CANDIDATE.read_text(encoding="utf-8"))
    expected = build_notebook()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    tool_source, runtime_source = _public_sources()
    sources = [source(cell) for cell in notebook["cells"]]
    control_sources = [source(cell) for cell in control["cells"]]
    all_source = "\n".join(sources)
    inserted = sources[22:24]
    activation = sources[24] if len(sources) > 24 else ""
    shifted_changed = [
        index
        for index, (before, after) in enumerate(
            zip(control_sources, sources[:22] + sources[24:])
        )
        if before != after
    ]
    compile_errors = []
    for index, (cell, text) in enumerate(zip(notebook["cells"], sources)):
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
    control_arm = plan["arms"]["control"]
    treatment_arm = plan["arms"]["treatment"]
    checks = {
        "h71_control_hash_unchanged": (
            sha256(CONTROL_NOTEBOOK) == CONTROL_NOTEBOOK_SHA256
        ),
        "original_scored_notebook_hash_unchanged": (
            sha256(ORIGINAL_CANDIDATE) == ORIGINAL_NOTEBOOK_SHA256
        ),
        "public_notebook_hash_unchanged": (
            sha256(PUBLIC_NOTEBOOK) == PUBLIC_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "adds_two_module_cells": len(sources) == len(control_sources) + 2,
        "only_title_insertions_activation_changed": (
            shifted_changed == [0, 22]
        ),
        "tools_module_byte_exact": (
            inserted[0]
            == "%%writefile /kaggle/arc3_adaptive_tools.py\n" + tool_source
        ),
        "runtime_module_byte_exact": (
            inserted[1]
            == "%%writefile /kaggle/arc3_adaptive_runtime.py\n"
            + runtime_source
        ),
        "tools_source_hash_exact": (
            hashlib.sha256(tool_source.encode("utf-8")).hexdigest()
            == TOOLS_SOURCE_SHA256
        ),
        "runtime_source_hash_exact": (
            hashlib.sha256(runtime_source.encode("utf-8")).hexdigest()
            == RUNTIME_SOURCE_SHA256
        ),
        "activation_byte_exact": activation == _activation_source(),
        "toolkit_install_once": activation.count(
            "_adaptive_runtime.install("
        )
        == 1,
        "toolkit_fail_open": (
            '"installed": False' in activation
            and '"fail_open": True' in activation
        ),
        "scoring_prompt_preserved_once": all_source.count(
            'ARC3_SYSTEM_PROMPT_PREFIX"] ='
        )
        == 1,
        "length_patch_preserved_once": all_source.count(
            "ARC3_LENGTH_NUDGE_PATCH_APPLIED"
        )
        == 1,
        "dead_stub_preserved_once": activation.count(
            '"ARC3_STUB_DEAD_REASONING"] = "1"'
        )
        == 1,
        "summary_still_disabled": (
            "ARC3_SUMMARY_INTERVAL_TOKENS" not in activation
            and "ARC3_SUMMARY_PROMPT_PREFIX" not in all_source
        ),
        "adaptive_context_still_absent": (
            "ARC3_ADAPTIVE_CONTEXT_BUDGET" not in all_source
        ),
        "scored_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(original)
        ),
        "control_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(control)
        ),
        "scored_harness_patch_byte_exact": (
            _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            )
            == _extract_uncompressed_writefile_hash(
                original,
                "/kaggle/harness-changes.patch",
            )
        ),
        "control_harness_patch_byte_exact": (
            _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            )
            == _extract_uncompressed_writefile_hash(
                control,
                "/kaggle/harness-changes.patch",
            )
        ),
        "scored_gameplay_policy_exact": (
            _policy_spans(notebook) == _policy_spans(original)
        ),
        "control_gameplay_policy_exact": (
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
            "competitions submit" not in all_source
            and "competition_submit(" not in all_source
        ),
        "manifest_control_hash": manifest["control"]["notebook_sha256"]
        == CONTROL_NOTEBOOK_SHA256,
        "manifest_public_hashes": (
            manifest["public_source"]["notebook_sha256"]
            == PUBLIC_NOTEBOOK_SHA256
            and manifest["public_source"]["tools_source_sha256"]
            == TOOLS_SOURCE_SHA256
            and manifest["public_source"]["runtime_source_sha256"]
            == RUNTIME_SOURCE_SHA256
        ),
        "manifest_tools_exact": set(
            manifest["single_treatment"]["tools"]
        )
        == {
            "board",
            "scene",
            "route",
            "bounded_search",
            "solve_toggle",
            "check_model",
            "follow_plan",
            "notes",
        },
        "manifest_memory_limit": manifest["single_treatment"][
            "memory_limit_bytes"
        ]
        == 16384,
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
        "plan_control_is_h71": (
            control_arm["kernel"]
            == "intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt"
            and control_arm["notebook_sha256"]
            == CONTROL_NOTEBOOK_SHA256
        ),
        "plan_treatment_is_h81": (
            treatment_arm["kernel"] == KERNEL_ID
            and treatment_arm["notebook_sha256"] == sha256(notebook_path)
        ),
        "plan_is_one_pass": (
            plan["panel"] == "dev_default_10"
            and plan["target_passes"] == 1
            and plan["seeds"] == [0]
        ),
        "plan_does_not_authorize_remote_actions": all(
            value is False
            for value in plan["authorization"].values()
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate_dir": str(candidate_dir),
        "control_notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        "candidate_notebook_sha256": sha256(notebook_path),
        "candidate_notebook_bytes": notebook_path.stat().st_size,
        "public_notebook_sha256": PUBLIC_NOTEBOOK_SHA256,
        "tools_source_sha256": TOOLS_SOURCE_SHA256,
        "runtime_source_sha256": RUNTIME_SOURCE_SHA256,
        "shifted_changed_cell_indices": shifted_changed,
        "inserted_cell_indices": [22, 23],
        "activation_cell_index": 24,
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": not failed,
        "confirmed_delta_vs_h71": 0.0,
        "claim_boundary": (
            "Fail-closed package validation only. Full runtime installation "
            "and helper behavior are checked separately; no score is claimed."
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
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(
        args.candidate_dir,
        plan_path=args.plan,
        output=args.output,
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
