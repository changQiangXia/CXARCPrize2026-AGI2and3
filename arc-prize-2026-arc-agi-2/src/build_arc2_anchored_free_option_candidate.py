"""Build the anchored structural composite plus exact-rule free option."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_anchored_structural_composite_candidate import (  # noqa: E402
    transform as build_parent,
)
from src.build_arc2_free_option_exact_rules_candidate import (  # noqa: E402
    FILL_SOURCE,
    RULE_SOURCE,
    _extend_finalizer,
    _source,
    _writefile_cell,
)


OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_d4_anchored_free_option"
)
SOURCE_NOTEBOOK_NAME = "source.ipynb"
KERNEL_ID = (
    "intoxicatinglips/"
    "arc2-d4-anchored-structural-free-option"
)
KERNEL_TITLE = "ARC2 D4 Anchored Structural Free Option"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def transform() -> tuple[dict, dict, dict, dict[str, bool]]:
    notebook, metadata, manifest, parent_checks = build_parent()
    notebook = copy.deepcopy(notebook)
    metadata = copy.deepcopy(metadata)
    manifest = copy.deepcopy(manifest)
    cells = notebook["cells"]
    finalizer_indices = [
        index
        for index, cell in enumerate(cells)
        if "from astra_bridge import run_expert" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError("finalizer cell not found")
    finalizer_index = finalizer_indices[0]
    finalizer = cells[finalizer_index]
    finalizer_source = _source(finalizer).replace(
        '    print("*** Astra expert fail-open:", expert_status)\n\n'
        "for task_id, outputs in submission.items():",
        '    print("*** Astra expert fail-open:", expert_status)\n\n\n'
        "for task_id, outputs in submission.items():",
        1,
    )
    finalizer["source"] = _lines(
        _extend_finalizer(finalizer_source)
    )
    cells[finalizer_index:finalizer_index] = [
        _writefile_cell(
            "exact_rule_library.py",
            RULE_SOURCE.read_text(encoding="utf-8"),
        ),
        _writefile_cell(
            "exact_rule_duplicate_fill.py",
            FILL_SOURCE.read_text(encoding="utf-8"),
        ),
    ]
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": SOURCE_NOTEBOOK_NAME,
            "is_private": True,
        }
    )
    joined = "\n".join(_source(cell) for cell in cells)
    fill_source = FILL_SOURCE.read_text(encoding="utf-8")
    checks = {
        **parent_checks,
        "exact_rule_library_present": (
            joined.count("%%writefile exact_rule_library.py\n") == 1
        ),
        "duplicate_fill_module_present": (
            joined.count("%%writefile exact_rule_duplicate_fill.py\n") == 1
        ),
        "duplicate_only_gate": (
            "if first != second:" in fill_source
            and '"filled_duplicate_slot"' in fill_source
        ),
        "ambiguous_rules_abstain": (
            '"status": "ambiguous"' in fill_source
        ),
        "attempt1_frozen_after_rules": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
        "rule_overlay_fail_open": (
            "Exact-rule free option fail-open" in joined
            and "submission = pre_rule_submission" in joined
        ),
        "rule_source_mit0": (
            "SPDX-License-Identifier: MIT-0"
            in RULE_SOURCE.read_text(encoding="utf-8")
        ),
        "kernel_id_exact": metadata.get("id") == KERNEL_ID,
        "kernel_title_exact": metadata.get("title") == KERNEL_TITLE,
    }
    if not all(checks.values()):
        raise RuntimeError(f"anchored free-option build failed: {checks}")
    manifest["kernel_id"] = KERNEL_ID
    manifest["kernel_title"] = KERNEL_TITLE
    manifest["variant"]["kernel_id"] = KERNEL_ID
    manifest["variant"]["kernel_title"] = KERNEL_TITLE
    manifest["exact_rule_free_option"] = {
        "source": str(RULE_SOURCE),
        "source_sha256": _sha(RULE_SOURCE),
        "source_license": "MIT-0",
        "fill_module": str(FILL_SOURCE),
        "fill_module_sha256": _sha(FILL_SOURCE),
        "gate": "attempt_1 == attempt_2",
        "attempt_1_frozen": True,
        "unique_rule_output_required": True,
        "fail_open": True,
        "training_audit": {
            "tasks": 1000,
            "outputs": 1076,
            "unique_predictions": 310,
            "unique_exact": 310,
            "wrong": 0,
            "errors": 0,
        },
        "test_shaped_probe": {
            "tasks": 240,
            "outputs": 259,
            "unique_predictions": 68,
            "unique_exact": 68,
            "wrong": 0,
            "labels_available": True,
            "label_source": "public ARC-AGI-2 training solutions",
        },
        "claim_boundary": (
            "The duplicate-only gate is monotone for exact-match scoring. "
            "All 68 activated test-shaped predictions are exact against "
            "public training solutions; inference uses no answer lookup."
        ),
    }
    manifest["construction_checks"] = checks
    manifest["authorization"] = {
        "kernel_push_authorized": False,
        "remote_dev_authorized": False,
        "competition_submission_authorized": False,
    }
    return notebook, metadata, manifest, checks


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / SOURCE_NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    readme_path = output_dir / "README.md"
    manifest_path = output_dir / "candidate_manifest.json"
    paths = (notebook_path, metadata_path, readme_path, manifest_path)
    if not force and any(path.exists() for path in paths):
        raise RuntimeError(f"output already exists: {output_dir}")
    notebook, metadata, manifest, checks = transform()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, indent=1) + "\n",
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    readme_path.write_text(
        "# ARC2 D4 Anchored Structural Free Option\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Base: anchored D4 adapter + Astra + structural V23\n"
        "- Adds the monotone duplicate-only exact-rule option\n"
        "- `attempt_1` is always frozen\n"
        "- Multiple distinct rule outputs abstain\n"
        "- Every overlay is fail-open and attempt-2-only\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest["candidate"] = str(output_dir)
    manifest["files"] = {
        "notebook": {
            "path": str(notebook_path),
            "sha256": _sha(notebook_path),
            "bytes": notebook_path.stat().st_size,
        },
        "metadata": {
            "path": str(metadata_path),
            "sha256": _sha(metadata_path),
            "bytes": metadata_path.stat().st_size,
        },
        "readme": {
            "path": str(readme_path),
            "sha256": _sha(readme_path),
            "bytes": readme_path.stat().st_size,
        },
    }
    manifest["construction_checks"] = checks
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest["files"]["manifest"] = {
        "path": str(manifest_path),
        "sha256": _sha(manifest_path),
        "bytes": manifest_path.stat().st_size,
    }
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output_dir, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
