"""Fail-closed validation for the pure summary/current rescue candidate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_adaptive_floor_structured_summary_candidate import (
    HANDOFF_SUMMARY_PROMPT_PREFIX,
)
from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_memory_v3_pure_summary_current_candidate import (
    BASE_NOTEBOOK,
    BASE_NOTEBOOK_SHA256,
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    OUTPUT_DIR,
    NOTEBOOK_NAME,
    _assert_base_cells_preserved,
    build_notebook,
)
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
    / "ARC3_MEMORY_V3_PURE_SUMMARY_CURRENT_VALIDATION.json"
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
    base = json.loads(BASE_NOTEBOOK.read_text(encoding="utf-8"))
    expected = build_notebook()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    candidate_sources = [source(cell) for cell in notebook["cells"]]
    control_sources = [source(cell) for cell in control["cells"]]
    all_source = "\n".join(candidate_sources)
    extras = _assert_base_cells_preserved(notebook)
    activation_matches = [
        index
        for index, text in enumerate(candidate_sources)
        if "ARC3_PURE_SUMMARY_STATUS" in text
    ]
    activation_index = (
        activation_matches[0] if len(activation_matches) == 1 else -1
    )
    activation = (
        candidate_sources[activation_index] if activation_index >= 0 else ""
    )
    patch_markers = (
        "ARC3_LENGTH_NUDGE_PATCH_APPLIED",
        "ARC3_STRUCTURED_SUMMARY_PATCH_APPLIED",
        "ARC3_SUMMARY_CURRENT_NORMALIZER_APPLIED",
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
    current_patch = next(
        text
        for text in candidate_sources
        if "ARC3_SUMMARY_CURRENT_NORMALIZER_APPLIED" in text
    )
    control_current_patch = next(
        text
        for text in control_sources
        if "ARC3_SUMMARY_CURRENT_NORMALIZER_APPLIED" in text
    )
    checks = {
        "h65_control_hash_unchanged": (
            sha256(CONTROL_NOTEBOOK) == CONTROL_NOTEBOOK_SHA256
        ),
        "startup_base_hash_unchanged": (
            sha256(BASE_NOTEBOOK) == BASE_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "startup_base_cells_preserved": extras == [7, 8, 9, 24],
        "cell_count_exact": len(candidate_sources) == len(base["cells"]) + 4,
        "adaptive_module_absent": (
            "%%writefile /kaggle/arc3_adaptive_context_budget.py"
            not in all_source
        ),
        "adaptive_activation_absent": (
            "ARC3_ADAPTIVE_CONTEXT_BUDGET" not in all_source
        ),
        "adaptive_breaker_absent": (
            "%%writefile /kaggle/arc3_composite_circuit_breaker.py"
            not in all_source
        ),
        "adaptive_capture_absent": (
            "# Capture exact original memory-v3 methods"
            not in all_source
        ),
        "pure_activation_unique": len(activation_matches) == 1,
        "summary_replacement_enabled": activation.count(
            '"ARC3_SUMMARY_REPLACES_HISTORY": "1"'
        )
        == 1,
        "summary_interval_exact": activation.count(
            '"ARC3_SUMMARY_INTERVAL_TOKENS": "8192"'
        )
        == 1,
        "summary_thinking_disabled": activation.count(
            '"ARC3_SUMMARY_ENABLE_THINKING": "0"'
        )
        == 1,
        "summary_cap_exact": activation.count(
            '"ARC3_SUMMARY_MAX_GEN": "12288"'
        )
        == 1,
        "dead_reasoning_stub_enabled": activation.count(
            '"ARC3_STUB_DEAD_REASONING": "1"'
        )
        == 1,
        "handoff_prompt_exact": (
            repr(HANDOFF_SUMMARY_PROMPT_PREFIX) in activation
        ),
        "three_patch_cells_unique": all(
            all_source.count(marker) == 1 for marker in patch_markers
        ),
        "current_normalizer_source_exact": (
            current_patch == control_current_patch
        ),
        "solved_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(base)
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
        "gameplay_policy_env_exact": (
            _policy_spans(notebook) == _policy_spans(base)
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
        "manifest_source_control_hash": manifest["source_control"][
            "notebook_sha256"
        ]
        == CONTROL_NOTEBOOK_SHA256,
        "manifest_policy_base_hash": manifest["policy_base"][
            "notebook_sha256"
        ]
        == BASE_NOTEBOOK_SHA256,
        "manifest_extra_indexes": manifest["change"][
            "added_extra_cell_indexes"
        ]
        == extras,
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
        "source_control_notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        "policy_base_notebook_sha256": BASE_NOTEBOOK_SHA256,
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
            "Pure summary/current package validation only. No remote dev or "
            "score exists."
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
