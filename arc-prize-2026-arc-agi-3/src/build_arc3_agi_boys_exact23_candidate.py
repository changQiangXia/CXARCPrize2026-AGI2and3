"""Build a sanitized 23-cell copy of the archived AGI Boys v83 notebook.

All cell source strings are preserved byte-for-byte. Outputs, execution
counts, and papermill execution metadata are stripped so the private notebook
can be uploaded under Kaggle's size limit.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import nbformat

from src.audit_arc3_agi_boys_notebook import (
    _canonical_source_hash,
    _cell_sources,
)


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_NOTEBOOK = (
    ROOT
    / "research"
    / "external_notebooks"
    / "the_agi_boys"
    / "v083__scriptVersionId-359573474"
    / "source.ipynb"
)
PUBLIC_NOTEBOOK_SHA256 = (
    "8221f1e64ad7d4c8b3ecbbcbd83f68c9469707246484b0bbcaa5254da809905e"
)
PUBLIC_CANONICAL_SHA256 = (
    "fd2aacbce9d12da74fc884fbf52f49a1b982aa22980226222b46fa2af3b9ef49"
)
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_agi_boys_v83_exact23"
NOTEBOOK_NAME = "arc3_agi_boys_v83_exact23.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-agi-boys-v83-exact23"
KERNEL_TITLE = "ARC3 AGI Boys v83 Exact23"
METADATA_TEMPLATE = (
    ROOT
    / "kaggle_kernels"
    / "arc3_agi_boys_public_control_clean"
    / "kernel-metadata.json"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sanitized_notebook() -> dict[str, Any]:
    if sha256(PUBLIC_NOTEBOOK) != PUBLIC_NOTEBOOK_SHA256:
        raise RuntimeError("archived public AGI Boys v83 hash changed")
    public = json.loads(PUBLIC_NOTEBOOK.read_text(encoding="utf-8"))
    if len(public.get("cells") or []) != 23:
        raise RuntimeError(f"unexpected public cell count: {len(public['cells'])}")
    cells = copy.deepcopy(public["cells"])
    for cell in cells:
        if cell.get("cell_type") == "code":
            cell["outputs"] = []
            cell["execution_count"] = None
        metadata = dict(cell.get("metadata") or {})
        metadata.pop("papermill", None)
        metadata.pop("execution", None)
        cell["metadata"] = metadata
    notebook = {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "name": "python",
                "version": "3.12",
                "mimetype": "text/x-python",
                "file_extension": ".py",
                "pygments_lexer": "ipython3",
                "codemirror_mode": {"name": "ipython", "version": 3},
                "nbconvert_exporter": "python",
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    if _canonical_source_hash(notebook) != PUBLIC_CANONICAL_SHA256:
        raise RuntimeError("sanitized notebook changed any cell source")
    nbformat.validate(nbformat.from_dict(notebook))
    return notebook


def _metadata() -> dict[str, Any]:
    metadata = json.loads(METADATA_TEMPLATE.read_text(encoding="utf-8"))
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
            "enable_internet": False,
        }
    )
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    readme_path = output_dir / "README.md"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path, readme_path)
    ):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    notebook = _sanitized_notebook()
    metadata = _metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    readme_path.write_text(
        f"# {KERNEL_TITLE}\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Upstream public kernel: "
        "`romantamrazov/the-agi-boys-i-am-better` version `83`\n"
        "- Historical public score: `35.35`\n"
        f"- Public source SHA-256: `{PUBLIC_NOTEBOOK_SHA256}`\n"
        f"- Canonical cell-source SHA-256: `{PUBLIC_CANONICAL_SHA256}`\n"
        "- Cells: `23`, source-identical to v83\n"
        "- Outputs and papermill execution metadata removed\n"
        "- Upload size below Kaggle's 1 MB notebook limit\n\n"
        "This is a sanitized reproducibility control, not a new mechanism. "
        "The original notebook's credit and third-party license statements are "
        "preserved in cell 0. No push, dev, or scoring submission is "
        "authorized.\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": "2026-10-31T07:50:00Z",
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "role": "exact_public_control",
        "upstream": {
            "kernel": "romantamrazov/the-agi-boys-i-am-better",
            "version": 83,
            "historical_public_score": 35.35,
            "source_sha256": PUBLIC_NOTEBOOK_SHA256,
            "canonical_cell_source_sha256": PUBLIC_CANONICAL_SHA256,
        },
        "sanitization": {
            "cell_count": 23,
            "cell_source_exact": True,
            "outputs_removed": True,
            "execution_counts_cleared": True,
            "papermill_metadata_removed": True,
            "business_logic_changed": False,
        },
        "promotion_status": "held_exact_public_reproducibility_control",
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "readme": {
                "path": str(readme_path),
                "sha256": sha256(readme_path),
            },
        },
        "claim_boundary": (
            "Exact source reproduction control only. The historical score was "
            "one stochastic run; cold-start failure and hidden-score variance "
            "remain material."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    manifest = build(args.output, force=args.force)
    print(
        json.dumps(
            {
                "candidate": manifest["candidate"],
                "kernel_id": manifest["kernel_id"],
                "notebook_sha256": manifest["files"]["notebook"]["sha256"],
                "notebook_bytes": Path(
                    manifest["files"]["notebook"]["path"]
                ).stat().st_size,
                "canonical_cell_source_sha256": manifest["upstream"][
                    "canonical_cell_source_sha256"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
