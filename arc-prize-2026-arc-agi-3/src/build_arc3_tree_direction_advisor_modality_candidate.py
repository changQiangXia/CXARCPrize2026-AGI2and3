"""Add modality abstention and SPACE reorder to the memory tree finalist."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc3_composite_candidate import lines, sha256, source
from src.build_arc3_tree_direction_advisor_candidate import (
    ADVISOR_DATASET,
    MIN_MARGIN,
    MODEL_FILENAME,
    _activation_source as _control_activation_source,
)


ROOT = Path(__file__).resolve().parents[1]
CONTROL_DIR = ROOT / "kaggle_kernels" / "arc3_tree_direction_advisor"
CONTROL_NOTEBOOK = CONTROL_DIR / "arc3_tree_direction_advisor.ipynb"
CONTROL_NOTEBOOK_SHA256 = (
    "4a6c7d979262b62ac31961d7cd2399aa6fbb5658f49c9ffb5bd3f87cc8f6699a"
)
MODULE = ROOT / "src" / "arc3_tree_direction_advisor_modality.py"
OUTPUT_DIR = ROOT / "kaggle_kernels" / "arc3_tree_direction_advisor_modality"
NOTEBOOK_NAME = "arc3_tree_direction_advisor_modality.ipynb"
KERNEL_ID = "intoxicatinglips/arc3-tree-direction-advisor-modality"
KERNEL_TITLE = "ARC3 Tree Direction Advisor Modality"
SKIP_MOUSE_REPEAT = True
PREFER_NON_SPACE_SECOND = True


def _activation_source() -> str:
    source_text = _control_activation_source()
    anchor = "min_margin=0.04,\n"
    if source_text.count(anchor) != 1:
        raise RuntimeError("cannot locate activation margin option")
    return source_text.replace(
        anchor,
        anchor
        + f"        skip_mouse_repeat={SKIP_MOUSE_REPEAT},\n"
        + f"        prefer_non_space_second={PREFER_NON_SPACE_SECOND},\n",
        1,
    )


def build_notebook() -> dict[str, Any]:
    if sha256(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError(
            f"memory tree control hash changed: {sha256(CONTROL_NOTEBOOK)}"
        )
    notebook = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    cells = copy.deepcopy(notebook["cells"])
    title = source(cells[0])
    if title.count("# ARC3 Tree Direction Advisor") != 1:
        raise RuntimeError("expected one memory tree title")
    cells[0]["source"] = lines(
        title.replace(
            "# ARC3 Tree Direction Advisor",
            f"# {KERNEL_TITLE}",
            1,
        )
        + (
            "\nThis fallback keeps the memory-v3 tree finalist and adds only "
            "two read-only, candidate-set-preserving modality controls: "
            "abstain after MOUSE-last stalls and prefer a non-SPACE second "
            "candidate over SPACE when available.\n"
        )
    )
    module_cells = [
        index
        for index, cell in enumerate(cells)
        if source(cell).startswith(
            "%%writefile /kaggle/arc3_tree_direction_advisor.py"
        )
    ]
    if len(module_cells) != 1:
        raise RuntimeError(f"expected one module cell, found {module_cells}")
    cells[module_cells[0]]["source"] = lines(
        "%%writefile /kaggle/arc3_tree_direction_advisor.py\n"
        + MODULE.read_text(encoding="utf-8")
    )
    activation_cells = [
        index
        for index, cell in enumerate(cells)
        if "ARC3_TREE_DIRECTION_ADVISOR_STATUS" in source(cell)
    ]
    if len(activation_cells) != 1:
        raise RuntimeError(
            f"expected one activation cell, found {activation_cells}"
        )
    cells[activation_cells[0]]["source"] = lines(_activation_source())
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (CONTROL_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
    )
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
        }
    )
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"candidate output already exists: {output_dir}")
    control = json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    notebook = build_notebook()
    if len(notebook["cells"]) != len(control["cells"]):
        raise RuntimeError("modality fallback must not add/remove cells")
    allowed = {
        0,
        next(
            i
            for i, cell in enumerate(notebook["cells"])
            if source(cell).startswith(
                "%%writefile /kaggle/arc3_tree_direction_advisor.py"
            )
        ),
        next(
            i
            for i, cell in enumerate(notebook["cells"])
            if "ARC3_TREE_DIRECTION_ADVISOR_STATUS" in source(cell)
        ),
    }
    differences = [
        index
        for index in range(len(control["cells"]))
        if source(notebook["cells"][index]) != source(control["cells"][index])
    ]
    if set(differences) != allowed:
        raise RuntimeError(f"unexpected changed cells: {differences}")
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC3 Tree Direction Advisor Modality\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `arc3_tree_direction_advisor`\n"
        "- Base: memory-v3 tree finalist\n"
        "- Treatment: MOUSE-last abstention and non-SPACE second-choice reorder\n"
        "- Candidate set: unchanged\n"
        "- Push/dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "candidate": CONTROL_DIR.name,
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
            "module_sha256": sha256(
                ROOT / "src" / "arc3_tree_direction_advisor.py"
            ),
        },
        "single_treatment": {
            "name": "modality_gated_tree_reorder",
            "module_sha256": sha256(MODULE),
            "tree_dataset": ADVISOR_DATASET,
            "tree_model": MODEL_FILENAME,
            "min_margin": MIN_MARGIN,
            "skip_mouse_repeat": SKIP_MOUSE_REPEAT,
            "prefer_non_space_second": PREFER_NON_SPACE_SECOND,
            "candidate_set_preserved": True,
            "read_only": True,
            "fail_open": True,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_after_dev_authorized": False,
        },
        "files": {
            name: {
                "path": str(path),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
            }
            for name, path in paths.items()
            if name != "manifest" and path.exists()
        },
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    import argparse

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
