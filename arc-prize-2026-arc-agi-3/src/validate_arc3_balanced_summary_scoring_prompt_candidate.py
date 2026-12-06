"""Fail-closed validation for H69 plus the scoring/pacing prompt."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import nbformat

from src.arc3_prompt_addenda import COMPETITION_SCORING_AND_PACING_PROMPT
from src.build_arc3_balanced_summary_scoring_prompt_candidate import (
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    _activation_source,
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
    ROOT / "research" / "ARC3_BALANCED_SUMMARY_SCORING_PROMPT_VALIDATION.json"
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
    all_source = "\n".join(candidate_sources)
    changed = [
        index
        for index, (left, right) in enumerate(
            zip(control_sources, candidate_sources)
        )
        if left != right
    ]
    activation = (
        candidate_sources[24] if len(candidate_sources) > 24 else ""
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
    prompt_hash = hashlib.sha256(
        COMPETITION_SCORING_AND_PACING_PROMPT.encode("utf-8")
    ).hexdigest()
    checks = {
        "h69_control_hash_unchanged": (
            sha256(CONTROL_NOTEBOOK) == CONTROL_NOTEBOOK_SHA256
        ),
        "candidate_matches_deterministic_builder": notebook == expected,
        "same_cell_count": len(candidate_sources) == len(control_sources),
        "only_title_and_activation_changed": changed == [0, 24],
        "activation_byte_exact": activation
        == _activation_source(control_sources[24]),
        "scoring_prompt_embedded_exactly": repr(
            COMPETITION_SCORING_AND_PACING_PROMPT
        )
        in activation,
        "scoring_prompt_assignment_once": all_source.count(
            'ARC3_SYSTEM_PROMPT_PREFIX"] ='
        )
        == 1,
        "balanced_interval_preserved": (
            '"ARC3_SUMMARY_INTERVAL_TOKENS": "12288"' in activation
        ),
        "bounded_summary_cap_preserved": (
            '"ARC3_SUMMARY_MAX_GEN": "4096"' in activation
        ),
        "handoff_prompt_preserved": (
            '"ARC3_SUMMARY_PROMPT_PREFIX"' in activation
            and "Return exactly seven labeled bullets" in activation
        ),
        "current_normalizer_preserved": (
            "ARC3_SUMMARY_CURRENT_NORMALIZER_APPLIED" in all_source
        ),
        "length_patch_preserved": (
            "ARC3_LENGTH_NUDGE_PATCH_APPLIED" in all_source
        ),
        "dead_stub_preserved": (
            '"ARC3_STUB_DEAD_REASONING": "1"' in activation
        ),
        "adaptive_still_absent": (
            "ARC3_ADAPTIVE_CONTEXT_BUDGET" not in all_source
            and "arc3_adaptive_context_budget" not in all_source
        ),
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
            "competitions submit" not in all_source
            and "competition_submit(" not in all_source
        ),
        "manifest_control_hash": manifest["control"]["notebook_sha256"]
        == CONTROL_NOTEBOOK_SHA256,
        "manifest_prompt_hash": manifest["single_treatment"][
            "prompt_sha256"
        ]
        == prompt_hash,
        "manifest_prompt_length": manifest["single_treatment"][
            "prompt_chars"
        ]
        == len(COMPETITION_SCORING_AND_PACING_PROMPT),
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
        "changed_cell_indices": changed,
        "prompt_chars": len(COMPETITION_SCORING_AND_PACING_PROMPT),
        "compile_errors": compile_errors,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "ready_for_dev_request": False,
        "confirmed_delta_vs_h69": 0.0,
        "claim_boundary": (
            "Deferred finalist stack validation only. H69 and H71 must pass "
            "their independent matched gates before this package is tested."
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
