"""Validate the AGI Boys v83 solved-memory-only candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import nbformat

from src.build_arc3_agi_boys_solved_memory_candidate import (
    CONTROL_NOTEBOOK,
    CONTROL_NOTEBOOK_SHA256,
    KERNEL_ID,
    NOTEBOOK_NAME,
    OUTPUT_DIR,
    PROFILE_ANCHOR,
    PROFILE_TREATMENT,
    build_notebook,
    sha256,
)
from src.build_arc3_composite_candidate import source


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_AGI_BOYS_SOLVED_MEMORY_V3_VALIDATION.json"
)


def validate(
    candidate_dir: Path = OUTPUT_DIR,
    *,
    output: Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    candidate_dir = candidate_dir.resolve()
    notebook_path = candidate_dir / NOTEBOOK_NAME
    metadata_path = candidate_dir / "kernel-metadata.json"
    manifest_path = candidate_dir / "candidate_manifest.json"
    readme_path = candidate_dir / "README.md"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    changed = [
        index
        for index, (left, right) in enumerate(
            zip(control["cells"], notebook["cells"])
        )
        if source(left) != source(right)
    ]
    all_source = "\n".join(source(cell) for cell in notebook["cells"])
    profile = source(notebook["cells"][30])
    memory = source(notebook["cells"][12])
    control_memory = source(control["cells"][12])
    try:
        nbformat.validate(nbformat.from_dict(notebook))
        nbformat_valid = True
    except Exception:
        nbformat_valid = False
    checks = {
        "control_hash_unchanged": sha256(CONTROL_NOTEBOOK)
        == CONTROL_NOTEBOOK_SHA256,
        "cell_count_preserved": len(notebook["cells"])
        == len(control["cells"])
        == 45,
        "only_identity_and_profile_changed": changed == [0, 30],
        "candidate_matches_builder": notebook == build_notebook(),
        "profile_default_is_v3": PROFILE_TREATMENT in profile
        and PROFILE_ANCHOR not in profile,
        "all_profile_names_remain_available": (
            '"v3", "safe", "merged", "full", "agi_control", "agi_cache"'
            in profile
        ),
        "memory_module_exact": memory == control_memory,
        "memory_installer_present_once": all_source.count(
            "install_solved_level_memory("
        )
        == 1,
        "memory_enabled_by_profile": (
            '"ARC3_SOLVED_LEVEL_MEMORY": "1"' in profile
        ),
        "action_prior_off_in_v3": (
            '"ARC3_SLM_ACTION_PRIOR": "0"' in profile
        ),
        "evidence_loop_off_in_v3": (
            '"ARC3_EPISODIC_MEMORY": "0"' in profile
            and '"ARC3_EVIDENCE_LOOP": "0"' in profile
        ),
        "metadata_kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "metadata_private": metadata.get("is_private") is True,
        "metadata_offline": metadata.get("enable_internet") is False,
        "metadata_rtx": metadata.get("machine_shape")
        == "NvidiaRtxPro6000",
        "metadata_byod_digest_pinned": str(
            metadata.get("docker_image", "")
        ).startswith("gcr.io/kaggle-private-byod/python@sha256:"),
        "notebook_under_limit": notebook_path.stat().st_size < 1_000_000,
        "no_competition_submit_call": (
            "competitions submit" not in all_source
            and "competition_submit(" not in all_source
        ),
        "manifest_control_hash": manifest["control"]["notebook_sha256"]
        == CONTROL_NOTEBOOK_SHA256,
        "manifest_changed_cells": manifest["single_treatment"][
            "changed_cell_indices"
        ]
        == [0, 30],
        "manifest_mechanism_exact": (
            manifest["single_treatment"]["profile"] == "v3"
            and manifest["single_treatment"]["solved_level_memory"] is True
            and manifest["single_treatment"][
                "solved_level_action_prior"
            ]
            is False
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
        "nbformat_valid": nbformat_valid,
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "candidate": str(candidate_dir),
        "notebook_sha256": sha256(notebook_path),
        "notebook_bytes": notebook_path.stat().st_size,
        "changed_cell_indices": changed,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "promotion_status": manifest.get("promotion_status"),
        "claim_boundary": (
            "Static and package contract validation only. No remote dev, "
            "scoring, hidden-score, or production model behavior is measured."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.candidate, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
