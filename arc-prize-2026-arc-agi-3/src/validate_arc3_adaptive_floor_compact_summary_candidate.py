"""Fail-closed validation for the compact structured-summary candidate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_adaptive_floor_compact_summary_candidate import (
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    _compact_summary_activation_source,
    build_notebook,
)
from src.build_arc3_adaptive_floor_structured_summary_candidate import (
    COMPACT_SUMMARY_PROMPT_PREFIX,
    PATCH_AFTER,
    PATCH_BEFORE,
    _source_patch_cell_source,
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
    ROOT
    / "research"
    / "ARC3_ADAPTIVE_FLOOR_COMPACT_SUMMARY_VALIDATION.json"
)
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
        if "ARC3_STRUCTURED_SUMMARY_PATCH_APPLIED" in text
    ]
    patch_index = patch_matches[0] if len(patch_matches) == 1 else -1
    control_patch_index = next(
        index
        for index, text in enumerate(control_sources)
        if "ARC3_LENGTH_NUDGE_PATCH_APPLIED" in text
    )
    control_activation_index = next(
        index
        for index, text in enumerate(control_sources)
        if "ARC3_SEMANTIC_REPLACEMENT_STATUS" in text
    )
    activation_matches = [
        index
        for index, text in enumerate(candidate_sources)
        if "ARC3_COMPACT_SUMMARY_STATUS" in text
    ]
    activation_index = (
        activation_matches[0] if len(activation_matches) == 1 else -1
    )
    activation = (
        candidate_sources[activation_index] if activation_index >= 0 else ""
    )
    tool_agent_text = TOOL_AGENT_SOURCE.read_text(encoding="utf-8")
    patched_tool_agent = tool_agent_text.replace(PATCH_BEFORE, PATCH_AFTER, 1)
    try:
        compile(patched_tool_agent, str(TOOL_AGENT_SOURCE), "exec")
        patched_source_compiles = True
    except SyntaxError:
        patched_source_compiles = False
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
    treatment = manifest.get("single_treatment", {})
    checks = {
        "h60_control_hash_unchanged": (
            sha256(CONTROL_NOTEBOOK) == CONTROL_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "exactly_one_cell_added": (
            len(candidate_sources) == len(control_sources) + 1
        ),
        "patch_cell_unique": len(patch_matches) == 1,
        "patch_cell_after_length_nudge": patch_index
        == control_patch_index + 1,
        "patch_cell_byte_exact": (
            patch_index >= 0
            and candidate_sources[patch_index] == _source_patch_cell_source()
        ),
        "only_title_patch_and_activation_changed": (
            [
                text
                for index, text in enumerate(candidate_sources)
                if index not in {0, patch_index, activation_index}
            ]
            == [
                text
                for index, text in enumerate(control_sources)
                if index not in {0, control_activation_index}
            ]
        ),
        "patch_source_marker_unique": tool_agent_text.count(PATCH_BEFORE) == 1,
        "patched_harness_source_compiles": patched_source_compiles,
        "compact_activation_byte_exact": (
            activation == _compact_summary_activation_source() + "\n"
        ),
        "compact_prefix_assignment_once": activation.count(
            '"ARC3_SUMMARY_PROMPT_PREFIX"'
        )
        == 1,
        "compact_prefix_exact": (
            repr(COMPACT_SUMMARY_PROMPT_PREFIX) in activation
        ),
        "compact_prompt_has_hard_cap": (
            "under 900 characters" in COMPACT_SUMMARY_PROMPT_PREFIX
        ),
        "compact_prompt_blocks_repetition": (
            "Do not repeat" in COMPACT_SUMMARY_PROMPT_PREFIX
        ),
        "h60_replacement_policy_preserved": activation.count(
            '"ARC3_SUMMARY_REPLACES_HISTORY": "1"'
        )
        == 1,
        "summary_thinking_disabled": activation.count(
            '"ARC3_SUMMARY_ENABLE_THINKING": "0"'
        )
        == 1,
        "summary_cap_preserved": activation.count(
            '"ARC3_SUMMARY_MAX_GEN": "12288"'
        )
        == 1,
        "solved_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(control)
        ),
        "harness_patch_byte_exact": (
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
            treatment.get("env", {}).get("ARC3_SUMMARY_PROMPT_PREFIX")
            == COMPACT_SUMMARY_PROMPT_PREFIX
            and treatment.get("char_target") == 900
            and treatment.get("required_fields") == 7
        ),
        "manifest_surrogate_gate": (
            treatment.get("local_surrogate", {}).get(
                "fact_recall_delta"
            )
            > 0
            and treatment.get("local_surrogate", {}).get(
                "field_coverage_delta"
            )
            > 0
            and treatment.get("local_surrogate", {}).get(
                "summary_length_ratio_vs_generic"
            )
            <= 1.25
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
        "activation_cell_index": activation_index,
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": not failed,
        "confirmed_delta_vs_semantic_replacement": 0.0,
        "claim_boundary": (
            "Static/behavioral validation and a local 1.7B surrogate only. "
            "No remote dev or score exists."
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
