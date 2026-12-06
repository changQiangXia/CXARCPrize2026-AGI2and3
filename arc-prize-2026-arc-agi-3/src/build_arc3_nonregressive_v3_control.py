"""Build a same-source v3 control for the nonregressive ARC3 candidate."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import (
    compress_writefile_cells,
    find_unique,
    lines,
    sha256,
    source,
)
from src.build_arc3_nonregressive_candidate import (
    build_metadata as build_treatment_metadata,
    build_notebook as build_treatment_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_nonregressive_v3_control"
NOTEBOOK_NAME = "arc3_nonregressive_v3_control.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-nonregressive-v3-control"
KERNEL_TITLE = "ARC3 Nonregressive V3 Control"


def _replace_once(
    text: str,
    before: str,
    after: str,
    label: str,
) -> str:
    if text.count(before) != 1:
        raise RuntimeError(f"{label} must occur exactly once")
    return text.replace(before, after, 1)


def build_notebook() -> dict[str, Any]:
    notebook = build_treatment_notebook()
    cells = copy.deepcopy(notebook["cells"])
    profile_index = find_unique(
        cells,
        lambda text: "ARC3_COMPOSITE_PROFILE_STATUS" in text
        and 'environ.get("ARC3_COMPOSITE_PROFILE", "safe")' in text,
    )
    profile = _replace_once(
        source(cells[profile_index]),
        '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", "safe")',
        '_profile_os.environ.get("ARC3_COMPOSITE_PROFILE", "v3")',
        "v3 default profile",
    )
    cells[profile_index]["source"] = lines(profile)

    title_index = find_unique(
        cells,
        lambda text: text.startswith(
            "# ARC3 Nonregressive Memory Composite"
        ),
    )
    title = _replace_once(
        source(cells[title_index]),
        "# ARC3 Nonregressive Memory Composite\n",
        "# ARC3 Nonregressive V3 Control\n",
        "control title",
    )
    title = _replace_once(
        title,
        "defaults to a risk-reduced `safe` profile:\n\n",
        "is the same-source optional-layer-off control for matched runs:\n\n",
        "control title description",
    )
    title = _replace_once(
        title,
        "Optional activation is fail-open. `merged` adds deterministic "
        "epistemic/goal tools, prediction checks, and early fork on top of "
        "the safe controls; `full` reproduces the aggressive composite; "
        "`v3` disables every optional layer while retaining solved-level "
        "memory for matched controls.\n",
        "This artifact defaults to `ARC3_COMPOSITE_PROFILE=v3`, which "
        "disables every optional layer while retaining solved-level memory. "
        "It must not be treated as a scored candidate.\n",
        "control title profile note",
    )
    cells[title_index]["source"] = lines(title)
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = build_treatment_metadata()
    metadata["id"] = KERNEL_ID
    metadata["title"] = KERNEL_TITLE
    metadata["code_file"] = NOTEBOOK_NAME
    return metadata


def build(output_dir: Path = OUTPUT_DIR, *, force: bool = False) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    manifest_path = output_dir / "candidate_manifest.json"
    if not force and any(
        path.exists()
        for path in (notebook_path, metadata_path, manifest_path)
    ):
        raise RuntimeError(f"control output already exists: {output_dir}")

    treatment_notebook = build_treatment_notebook()
    control_notebook = build_notebook()
    treatment_cells = [
        source(cell) for cell in treatment_notebook["cells"]
    ]
    control_cells = [source(cell) for cell in control_notebook["cells"]]
    differing_cells = [
        index
        for index, (treatment, control) in enumerate(
            zip(treatment_cells, control_cells)
        )
        if treatment != control
    ]
    if len(treatment_cells) != len(control_cells) or len(differing_cells) != 2:
        raise RuntimeError(
            "v3 control must differ from treatment in exactly title and "
            f"profile cells; found {differing_cells}"
        )

    notebook = compress_writefile_cells(control_notebook)
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(
            notebook,
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "role": "same-source matched v3 control",
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "default_profile": "v3",
        "treatment_candidate": (
            "kaggle_kernels/candidate_duck_memory_composite_nonregressive"
        ),
        "difference_contract": {
            "source_cells_compared": len(control_cells),
            "differing_cell_indices": differing_cells,
            "allowed_differences": [
                "default ARC3_COMPOSITE_PROFILE literal: safe -> v3",
                "control title and identity text",
            ],
            "runtime_cells_identical": True,
        },
        "disabled_by_v3": [
            "top3 action prior",
            "hypothesis probe and retry",
            "prediction gate",
            "episodic evidence",
            "runtime postprocess",
            "phase failure memory",
            "epistemic tools",
            "goal predicate verifier",
        ],
        "retained_by_v3": [
            "solved-level memory",
        ],
        "files": {
            "notebook": {
                "path": str(notebook_path),
                "sha256": sha256(notebook_path),
            },
            "metadata": {
                "path": str(metadata_path),
                "sha256": sha256(metadata_path),
            },
            "treatment_notebook_source_sha256": hashlib.sha256(
                json.dumps(
                    treatment_cells,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest(),
            "control_notebook_source_sha256": hashlib.sha256(
                json.dumps(
                    control_cells,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest(),
        },
        "upload": {
            "notebook_bytes": notebook_path.stat().st_size,
            "limit_bytes": 1_000_000,
            "below_limit": notebook_path.stat().st_size < 1_000_000,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "claim_boundary": (
            "Local matched-control artifact only. Building it does not push, "
            "run, score, or authorize any Kaggle action."
        ),
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.output, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
