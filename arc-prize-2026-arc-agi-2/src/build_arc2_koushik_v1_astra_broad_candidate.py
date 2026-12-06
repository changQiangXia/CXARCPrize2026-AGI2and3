"""Build a shadow Koushik+Astra variant with no structural prefilter."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.build_arc2_koushik_v1_astra_candidate import (
    CONTROL_DIR,
    EXPERT_MODULES,
    EXPERT_NOTEBOOK,
    _source,
    _writefile_modules,
    build_notebook as build_narrow_notebook,
)


ROOT = Path(__file__).resolve().parents[1]
NARROW_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_expert"
OUTPUT_DIR = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_v1_astra_broad"
)
NOTEBOOK_NAME = "candidate_arc2_koushik_v1_astra_broad.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-koushik-v1-astra-broad"
KERNEL_TITLE = "ARC2 Koushik V1 Astra Broad Shadow"


def _broad_bridge(source: str) -> str:
    old = (
        "    colors=structural_colors(train_pairs,test_input)\n"
        "    if not colors:\n"
        "        return None,{'status':'abstain','reason':'shape/mask prefilter','sec':round(time.monotonic()-t0,3)}\n"
    )
    if source.count(old) != 1:
        raise RuntimeError("cannot locate Astra structural prefilter")
    source = source.replace(
        old,
        "    # Shadow comparison: retain LOO/uniqueness/confidence checks but\n"
        "    # do not require the narrow mask prefilter.\n"
        "    colors=None\n",
        1,
    )
    check = "        if color not in colors:\n"
    if source.count(check) != 1:
        raise RuntimeError("cannot locate Astra color consistency check")
    return source.replace(
        check,
        "        if colors is not None and color not in colors:\n",
        1,
    )


def build_notebook() -> dict[str, Any]:
    notebook = build_narrow_notebook()
    cells = copy.deepcopy(notebook["cells"])
    targets = [
        index
        for index, cell in enumerate(cells)
        if _source(cell).startswith("%%writefile astra_bridge.py")
    ]
    if len(targets) != 1:
        raise RuntimeError(f"expected one Astra bridge cell, found {targets}")
    header = "%%writefile astra_bridge.py\n"
    old = _source(cells[targets[0]])
    cells[targets[0]]["source"] = [
        line + "\n"
        for line in (
            header + _broad_bridge(old.split("\n", 1)[1])
        ).splitlines()
    ]
    notebook["cells"] = cells
    return notebook


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (NARROW_DIR / "kernel-metadata.json").read_text(encoding="utf-8")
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
    notebook = build_notebook()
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
        "# ARC2 Koushik V1 Astra Broad Shadow\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Control: `candidate_arc2_koushik_v1_astra_expert`\n"
        "- Difference: structural mask prefilter disabled; all other guards kept\n"
        "- attempt_1 is never modified\n"
        "- Public evaluation gain over narrow Astra: none\n"
        "- Public training extra candidate: `f9012d9b`, exact\n"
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
            "candidate": str(NARROW_DIR),
            "notebook_sha256": hashlib.sha256(
                (NARROW_DIR / "candidate_arc2_koushik_v1_astra_expert.ipynb").read_bytes()
            ).hexdigest(),
        },
        "single_treatment": {
            "name": "astra_no_structural_mask_prefilter",
            "loo_retained": True,
            "unique_model_retained": True,
            "confidence_gate_retained": True,
            "attempt_1_frozen": True,
            "shadow_only": True,
        },
        "evidence": {
            "public_eval_candidates": 1,
            "public_eval_exact": 1,
            "public_eval_false_positive": 0,
            "public_training_candidates": 2,
            "public_training_exact": 2,
            "public_training_false_positive": 0,
        },
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "files": {
            name: {
                "path": str(path),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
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
