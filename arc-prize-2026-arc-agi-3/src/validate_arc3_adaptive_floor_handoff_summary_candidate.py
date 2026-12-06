"""Fail-closed validation for the handoff-summary candidate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_adaptive_floor_handoff_summary_candidate import (
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    OUTPUT_DIR,
    NOTEBOOK_NAME,
    build_notebook,
)
from src.build_arc3_adaptive_floor_structured_summary_candidate import (
    HANDOFF_SUMMARY_PROMPT_PREFIX,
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
    / "ARC3_ADAPTIVE_FLOOR_HANDOFF_SUMMARY_VALIDATION.json"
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
    activation_matches = [
        index
        for index, text in enumerate(candidate_sources)
        if "ARC3_HANDOFF_SUMMARY_STATUS" in text
    ]
    activation_index = (
        activation_matches[0] if len(activation_matches) == 1 else -1
    )
    activation = (
        candidate_sources[activation_index] if activation_index >= 0 else ""
    )
    differing = [
        index
        for index, (left, right) in enumerate(
            zip(candidate_sources, control_sources)
        )
        if left != right
    ]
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
    local = treatment.get("local_surrogate", {})
    dev = local.get("local_dev_checkpoints", {}).get(
        "handoff_minus_compact",
        {},
    )
    holdout = local.get("public_transcript_holdout", {}).get(
        "handoff_minus_compact",
        {},
    )
    checks = {
        "h62_control_hash_unchanged": (
            sha256(CONTROL_NOTEBOOK) == CONTROL_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "same_cell_count": len(candidate_sources) == len(control_sources),
        "only_title_and_activation_changed": set(differing)
        == {0, activation_index},
        "handoff_status_unique": len(activation_matches) == 1,
        "compact_status_absent": (
            "ARC3_COMPACT_SUMMARY_STATUS" not in activation
        ),
        "handoff_prefix_assignment_once": activation.count(
            '"ARC3_SUMMARY_PROMPT_PREFIX"'
        )
        == 1,
        "handoff_prefix_exact": (
            repr(HANDOFF_SUMMARY_PROMPT_PREFIX) in activation
        ),
        "seven_labels_present": all(
            label + ":" in HANDOFF_SUMMARY_PROMPT_PREFIX
            for label in (
                "CURRENT",
                "VERIFIED",
                "REFUTED",
                "OPEN",
                "PLAN",
                "BUDGET",
                "LIMITS",
            )
        ),
        "hard_cap_present": (
            "at or below 900 characters"
            in HANDOFF_SUMMARY_PROMPT_PREFIX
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
            == HANDOFF_SUMMARY_PROMPT_PREFIX
            and treatment.get("char_target") == 900
            and treatment.get("required_fields") == 7
        ),
        "dev_fact_gate": (
            dev.get("game_macro_fact_recall", 0) > 0
            and dev.get(
                "fact_recall_cluster_bootstrap_95",
                [-1, -1],
            )[0]
            > 0
        ),
        "dev_field_gate": (
            dev.get("game_macro_field_coverage_rate", 0) > 0
            and dev.get(
                "field_coverage_cluster_bootstrap_95",
                [-1, -1],
            )[0]
            > 0
        ),
        "holdout_fact_gate": (
            holdout.get("game_macro_fact_recall", 0) > 0
            and holdout.get(
                "fact_recall_cluster_bootstrap_95",
                [-1, -1],
            )[0]
            > 0
        ),
        "holdout_field_gate": (
            holdout.get("game_macro_field_coverage_rate", 0) > 0
            and holdout.get(
                "field_coverage_cluster_bootstrap_95",
                [-1, -1],
            )[0]
            > 0
        ),
        "dev_length_gate": (
            dev.get("mean_summary_chars_ratio", 99) <= 1.25
        ),
        "holdout_length_gate": (
            holdout.get("mean_summary_chars_ratio", 99) <= 1.25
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
        "differing_cells": differing,
        "activation_cell_index": activation_index,
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": not failed,
        "confirmed_delta_vs_compact_summary": 0.0,
        "claim_boundary": (
            "Static validation plus a local Qwen3-1.7B prompt surrogate. "
            "No H62 or H63 remote dev or score exists."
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
