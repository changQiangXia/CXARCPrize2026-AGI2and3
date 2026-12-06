"""Build staged-LOO Koushik candidate with deterministic scoring seeds."""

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

from src.build_arc2_koushik_staged_loo_object_union_skip_candidate import (
    PARENT_DIR,
    PARENT_METADATA,
    PARENT_NOTEBOOK,
    build_metadata as build_parent_metadata,
    build_notebook as build_parent_notebook,
)
from src.build_arc2_koushik_v1_astra_stable_seed_candidate import (
    _stable_seed_source,
)


OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_staged_loo_stable_seed_object_union_skip"
)
NOTEBOOK_NAME = (
    "candidate_arc2_koushik_staged_loo_stable_seed_object_union_skip.ipynb"
)
KERNEL_ID = (
    "intoxicatinglips/arc2-koushik-staged-loo-stable-seed-object-union-skip"
)
KERNEL_TITLE = "ARC2 Koushik Staged LOO Stable Seed Object Union Skip"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, parent_checks = build_parent_notebook()
    notebook = copy.deepcopy(notebook)
    solver_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith("%%writefile arc_solver.py\n")
    ]
    if len(solver_indices) != 1:
        raise RuntimeError("staged solver cell not found")
    solver_index = solver_indices[0]
    solver = notebook["cells"][solver_index]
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
        **parent_checks,
        "stable_seed_defined_once": patched.count("def stable_seed(") == 1,
        "stable_seed_used_once": patched.count("stable_seed(bk)") == 1,
        "no_python_hash_seed": (
            "aug_dataset.augment(seed=hash(bk)" not in patched
        ),
        "zlib_import_present": "import zlib\n" in patched,
        "scoring_seed_replacement_exact": (
            "aug_dataset = aug_dataset.augment(seed=stable_seed(bk))\n"
            in patched
        ),
        "staged_solver_present": (
            "loo_stats = loo_trainer.train()" in joined
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"stable-seed staged build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict[str, Any]:
    metadata = build_parent_metadata()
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
        "# ARC2 Koushik Staged LOO Stable Seed Object Union Skip\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Parent: `{PARENT_DIR.name}`\n"
        "- Ordinary task TTT then staged LOO at learning rate 1e-5\n"
        "- Replaces process-random `hash(bk)` with `zlib.crc32(bk)`\n"
        "- Rule skip, expert overlay and attempt-1 guards preserved\n"
        "- Remote authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "parent": {
            "path": str(PARENT_DIR),
            "notebook": str(PARENT_NOTEBOOK),
            "notebook_sha256": _sha(PARENT_NOTEBOOK),
            "metadata": str(PARENT_METADATA),
            "metadata_sha256": _sha(PARENT_METADATA),
        },
        "single_treatment": {
            "name": "crc32_candidate_scoring_augmentation_seed",
            "replacement": (
                "augment(seed=hash(bk) % 1024**2) -> "
                "augment(seed=stable_seed(bk))"
            ),
            "model_unchanged": True,
            "ttt_unchanged": True,
            "loo_unchanged": True,
            "astra_unchanged": True,
            "selection_unchanged": True,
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
            "Determinism repair only. Exact-score improvement is not claimed "
            "until a matched local panel and remote dev are run."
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
