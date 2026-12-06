"""Validate the evaluation-only 25-game adaptive-floor v1 control."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_composite_candidate import sha256, source
from src.build_arc3_memory_v3_startup_hardened_candidate import (
    _extract_uncompressed_writefile_hash,
    _memory_source,
    _policy_spans,
)
from src.build_arc3_v1_public25_eval import (
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    SOURCE_NOTEBOOK,
    SOURCE_NOTEBOOK_SHA256,
    build_notebook,
)
from src.validate_arc3_adaptive_floor_stable_restore_candidate import (
    _compile_payload,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_V1_PUBLIC25_EVAL_VALIDATION.json"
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
    source_notebook = json.loads(SOURCE_NOTEBOOK.read_text(encoding="utf-8"))
    expected = build_notebook()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    candidate_sources = [source(cell) for cell in notebook["cells"]]
    source_sources = [source(cell) for cell in source_notebook["cells"]]
    changed = [
        index
        for index, (left, right) in enumerate(
            zip(source_sources, candidate_sources)
        )
        if left != right
    ]
    config_indices = [
        index
        for index, text in enumerate(candidate_sources)
        if "bm.solver.concurrency = 10" in text
        and "demo_excluded_games = [] if TRUE_SUBMISSION else []" in text
    ]
    config_index = config_indices[0] if len(config_indices) == 1 else -1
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
        "source_candidate_hash_unchanged": (
            sha256(SOURCE_NOTEBOOK) == SOURCE_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "same_cell_count": len(candidate_sources) == len(source_sources),
        "only_title_and_dev_config_changed": (
            config_index >= 0 and changed == [0, config_index]
        ),
        "all_public_games_admitted": (
            "demo_excluded_games = [] if TRUE_SUBMISSION else []"
            in candidate_sources[config_index]
        ),
        "ten_outer_streams": (
            "bm.solver.concurrency = 10" in candidate_sources[config_index]
        ),
        "solved_memory_byte_exact": (
            _memory_source(notebook) == _memory_source(source_notebook)
        ),
        "embedded_harness_patch_byte_exact": (
            _extract_uncompressed_writefile_hash(
                notebook,
                "/kaggle/harness-changes.patch",
            )
            == _extract_uncompressed_writefile_hash(
                source_notebook,
                "/kaggle/harness-changes.patch",
            )
        ),
        "competition_policy_env_exact": (
            _policy_spans(notebook) == _policy_spans(source_notebook)
        ),
        "code_cells_compile": not compile_errors,
        "nbformat_valid": nbformat_valid,
        "notebook_under_limit": notebook_path.stat().st_size < 1_000_000,
        "metadata_kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "metadata_private": metadata.get("is_private") is True,
        "metadata_offline": metadata.get("enable_internet") is False,
        "metadata_rtx": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "manifest_evaluation_only": (
            manifest.get("status") == "evaluation_only"
            and manifest.get("evaluation_only") is True
        ),
        "manifest_panel": (
            manifest["panel"]["games"] == 25
            and manifest["panel"]["outer_concurrency"] == 10
            and manifest["panel"]["passes"] == 1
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
        "no_competition_submit_call": (
            "competitions submit" not in "\n".join(candidate_sources)
            and "competition_submit(" not in "\n".join(candidate_sources)
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate_dir": str(candidate_dir),
        "source_candidate_notebook_sha256": SOURCE_NOTEBOOK_SHA256,
        "candidate_notebook_sha256": sha256(notebook_path),
        "candidate_notebook_bytes": notebook_path.stat().st_size,
        "changed_cell_indices": changed,
        "dev_config_cell_index": config_index,
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "evaluation_only": True,
        "ready_for_eval_push_request": not failed,
        "competition_submission_allowed": False,
        "claim_boundary": (
            "Evaluation-only 25-public-game copy of adaptive-floor v1. It "
            "must never be submitted to competition scoring."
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
