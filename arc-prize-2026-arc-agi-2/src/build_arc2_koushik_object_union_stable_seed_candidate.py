"""Stabilize the full Koushik/Astra/rule/structural candidate seed."""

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

from src.build_arc2_koushik_v1_astra_stable_seed_candidate import (
    _stable_seed_source,
)
from src.build_arc2_koushik_task_loo_object_union_skip_candidate import (
    _lines,
    _sha,
    _source,
)


CONTROL_DIR = (
    ROOT / "kaggle_kernels" / "candidate_arc2_koushik_aggressive_object_union_skip"
)
CONTROL_NOTEBOOK = (
    CONTROL_DIR / "candidate_arc2_koushik_aggressive_object_union_skip.ipynb"
)
CONTROL_NOTEBOOK_SHA256 = (
    "98ae73539edd31367215d005e0b90501837bba8d62223a60b0149d9a8957345f"
)
CONTROL_METADATA = CONTROL_DIR / "kernel-metadata.json"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_object_union_stable_seed"
)
NOTEBOOK_NAME = "candidate_arc2_koushik_object_union_stable_seed.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-koushik-object-union-stable-seed"
KERNEL_TITLE = "ARC2 Koushik Object Union Stable Seed"


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    if _sha(CONTROL_NOTEBOOK) != CONTROL_NOTEBOOK_SHA256:
        raise RuntimeError("Koushik object-union control hash changed")
    notebook = copy.deepcopy(
        json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    )
    solver_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith("%%writefile arc_solver.py\n")
    ]
    if len(solver_indices) != 1:
        raise RuntimeError("Koushik object-union solver cell not found")
    solver = notebook["cells"][solver_indices[0]]
    body = _source(solver).partition("\n")[2]
    patched = _stable_seed_source(body)
    compile(patched, "arc_solver.py", "exec")
    solver["source"] = _lines("%%writefile arc_solver.py\n" + patched)
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        "stable_seed_defined_once": patched.count("def stable_seed(") == 1,
        "stable_seed_used_once": patched.count("stable_seed(bk)") == 1,
        "no_python_hash_seed": "aug_dataset.augment(seed=hash(bk)" not in patched,
        "zlib_import_present": "import zlib\n" in patched,
        "astra_present": "astra_bridge.py" in joined,
        "structural_v23_present": "new_experts.py" in joined,
        "exact_rule_union_present": "exact_rule_library_union_extended" in joined,
        "rule_skip_present": "ARC_SKIP_TASKS_FILE" in joined,
        "attempt1_guard_present": 'after["attempt_1"] == before["attempt_1"]' in joined,
    }
    if not all(checks.values()):
        raise RuntimeError(f"Koushik object-union stable build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(CONTROL_METADATA.read_text(encoding="utf-8"))
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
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
        raise RuntimeError(f"output already exists: {output_dir}")
    notebook, checks = build_notebook()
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
        "# ARC2 Koushik Object Union Stable Seed\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Full Koushik/Astra/V23/exact-rule/object-union candidate\n"
        "- Only CRC32 scoring-augmentation seed changed\n"
        "- Rule skip and attempt-1 guards preserved\n"
        "- No remote authorization\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "path": str(CONTROL_DIR),
            "notebook_sha256": CONTROL_NOTEBOOK_SHA256,
        },
        "single_treatment": {
            "name": "stable_crc32_scoring_augmentation_seed",
            "model_unchanged": True,
            "ttt_unchanged": True,
            "astra_unchanged": True,
            "structural_v23_unchanged": True,
            "exact_rule_union_unchanged": True,
            "rule_skip_unchanged": True,
        },
        "construction_checks": checks,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "files": {
            "notebook": {
                "path": str(paths["notebook"]),
                "sha256": _sha(paths["notebook"]),
                "bytes": paths["notebook"].stat().st_size,
            },
            "metadata": {
                "path": str(paths["metadata"]),
                "sha256": _sha(paths["metadata"]),
                "bytes": paths["metadata"].stat().st_size,
            },
            "readme": {
                "path": str(paths["readme"]),
                "sha256": _sha(paths["readme"]),
                "bytes": paths["readme"].stat().st_size,
            },
        },
        "claim_boundary": (
            "This preserves the full high-score candidate and changes only a "
            "process-random scoring seed. No new exact-score claim is made."
        ),
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest["files"]["manifest"] = {
        "path": str(paths["manifest"]),
        "sha256": _sha(paths["manifest"]),
        "bytes": paths["manifest"].stat().st_size,
    }
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args.output_dir, force=args.force), indent=2))


if __name__ == "__main__":
    main()
