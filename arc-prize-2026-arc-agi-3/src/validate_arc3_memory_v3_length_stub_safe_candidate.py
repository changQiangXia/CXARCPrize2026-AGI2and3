"""Fail-closed validation for the low-risk length/dead-stub candidate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_memory_v3_length_stub_safe_candidate import (
    BASE_NOTEBOOK,
    BASE_NOTEBOOK_SHA256,
    KERNEL_ID,
    OUTPUT_DIR,
    NOTEBOOK_NAME,
    build_notebook,
)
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
V83_NOTEBOOK = (
    ROOT
    / "research/external_notebooks/the_agi_boys"
    / "v083__scriptVersionId-359573474/source.ipynb"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_MEMORY_V3_LENGTH_STUB_SAFE_VALIDATION.json"
)


def _setup_env_block(notebook: dict[str, Any]) -> str:
    for cell in notebook["cells"]:
        text = source(cell)
        if "setup_env = {" not in text:
            continue
        start = text.index("setup_env = {")
        end = text.index("\nif USE_PRIORITY_SCHEDULING:", start)
        return text[start:end]
    raise RuntimeError("setup_env block not found")


def _extra_indexes(notebook: dict[str, Any]) -> list[int]:
    base = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    base_sources = [source(cell) for cell in base["cells"]]
    candidate_sources = [source(cell) for cell in notebook["cells"]]
    base_index = 1
    extras = []
    for index, text in enumerate(candidate_sources):
        if index == 0:
            continue
        if base_index < len(base_sources) and text == base_sources[base_index]:
            base_index += 1
        else:
            extras.append(index)
    if base_index != len(base_sources):
        raise RuntimeError(f"base cells not preserved: {base_index}")
    return extras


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
    base = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    original = json.loads(ORIGINAL_CANDIDATE.read_text(encoding="utf-8"))
    v83 = json.loads(V83_NOTEBOOK.read_text(encoding="utf-8"))
    expected = build_notebook()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    candidate_sources = [source(cell) for cell in notebook["cells"]]
    all_source = "\n".join(candidate_sources)
    extras = _extra_indexes(notebook)
    activation_matches = [
        index
        for index, text in enumerate(candidate_sources)
        if "ARC3_LENGTH_STUB_STATUS" in text
    ]
    activation_index = (
        activation_matches[0] if len(activation_matches) == 1 else -1
    )
    activation = (
        candidate_sources[activation_index] if activation_index >= 0 else ""
    )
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
        "startup_base_hash_unchanged": (
            sha256(BASE_NOTEBOOK) == BASE_NOTEBOOK_SHA256
        ),
        "original_scored_notebook_hash_unchanged": (
            sha256(ORIGINAL_CANDIDATE) == ORIGINAL_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "base_cells_preserved": extras == [7, 22],
        "cell_count_exact": len(candidate_sources) == len(base["cells"]) + 2,
        "length_patch_unique": all_source.count(
            "ARC3_LENGTH_NUDGE_PATCH_APPLIED"
        )
        == 1,
        "dead_stub_enabled_once": activation.count(
            '"ARC3_STUB_DEAD_REASONING"] = "1"'
        )
        == 1,
        "summary_disabled": (
            "ARC3_SUMMARY_INTERVAL_TOKENS" not in activation
        ),
        "summary_prompt_absent": (
            "ARC3_SUMMARY_PROMPT_PREFIX" not in all_source
            and "ARC3_STRUCTURED_SUMMARY_PATCH_APPLIED" not in all_source
        ),
        "current_normalizer_absent": (
            "ARC3_SUMMARY_CURRENT_NORMALIZER_APPLIED" not in all_source
        ),
        "adaptive_absent": (
            "ARC3_ADAPTIVE_CONTEXT_BUDGET" not in all_source
            and "arc3_adaptive_context_budget" not in all_source
        ),
        "public_v83_setup_env_byte_exact": (
            _setup_env_block(notebook) == _setup_env_block(v83)
        ),
        "solved_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(base)
        ),
        "scored_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(original)
        ),
        "harness_patch_byte_exact": (
            _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            )
            == _extract_uncompressed_writefile_hash(
                base,
                "/kaggle/harness-changes.patch",
            )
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
        "gameplay_policy_env_exact": (
            _policy_spans(notebook) == _policy_spans(base)
        ),
        "scored_gameplay_policy_env_exact": (
            _policy_spans(notebook) == _policy_spans(original)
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
        "manifest_policy_base_hash": manifest["policy_base"][
            "notebook_sha256"
        ]
        == BASE_NOTEBOOK_SHA256,
        "manifest_change_exact": manifest["change"]
        == {
            "name": "length_retry_and_dead_reasoning_stub",
            "length_patch": True,
            "dead_reasoning_stub": True,
            "summary_enabled": False,
            "adaptive_enabled": False,
        },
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
        "policy_base_notebook_sha256": BASE_NOTEBOOK_SHA256,
        "original_scored_notebook_sha256": ORIGINAL_NOTEBOOK_SHA256,
        "candidate_notebook_sha256": sha256(notebook_path),
        "candidate_notebook_bytes": notebook_path.stat().st_size,
        "extra_cell_indexes": extras,
        "activation_cell_index": activation_index,
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": not failed,
        "confirmed_delta_vs_30_23": 0.0,
        "claim_boundary": (
            "Low-risk length/dead-stub package validation only. No remote dev "
            "or score exists."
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
