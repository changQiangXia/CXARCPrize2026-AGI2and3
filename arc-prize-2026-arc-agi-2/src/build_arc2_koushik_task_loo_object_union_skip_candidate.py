"""Build the Koushik rule-skip candidate with per-task LOO adaptation."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
PARENT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_aggressive_object_union_skip"
)
PARENT_NOTEBOOK = (
    PARENT_DIR
    / "candidate_arc2_koushik_aggressive_object_union_skip.ipynb"
)
PARENT_METADATA = PARENT_DIR / "kernel-metadata.json"
LOO_SOURCE = ROOT / "src" / "arc2_task_loo_training.py"

OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_task_loo_object_union_skip"
)
NOTEBOOK_NAME = (
    "candidate_arc2_koushik_task_loo_object_union_skip.ipynb"
)
KERNEL_ID = (
    "intoxicatinglips/arc2-koushik-task-loo-object-union-skip"
)
KERNEL_TITLE = "ARC2 Koushik Task LOO Object Union Skip"

PARENT_NOTEBOOK_SHA256 = (
    "98ae73539edd31367215d005e0b90501837bba8d62223a60b0149d9a8957345f"
)
PARENT_METADATA_SHA256 = (
    "b01bb90f8b583d23bb8b91fc84b94d157ebe2401b1168b81deab75db7840564a"
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _writefile_cell(filename: str, source: str) -> dict[str, Any]:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(
            f"%%writefile {filename}\n" + source
        ),
    }


def _patch_solver(source: str) -> str:
    import_anchor = "from arc_loader import ArcDataset, QwenFormatter\n"
    import_patch = (
        import_anchor
        + "from arc2_task_loo_training import (\n"
        + "    append_task_loo_rows,\n"
        + "    build_task_loo_dataset,\n"
        + ")\n"
    )
    if source.count(import_anchor) != 1:
        raise RuntimeError("arc_solver import anchor not found")
    source = source.replace(import_anchor, import_patch, 1)
    train_anchor = (
        '        train_ds = puzzle_ds.augment('
        'n=16, shfl_keys=True, seed=1)\n'
    )
    train_patch = (
        train_anchor
        + '        loo_ds = build_task_loo_dataset(\n'
        + '            puzzle_ds,\n'
        + '            n_augment=1,\n'
        + '            seed=74,\n'
        + '        )\n'
        + '        train_ds = append_task_loo_rows(\n'
        + '            train_ds,\n'
        + '            loo_ds,\n'
        + '        )\n'
    )
    if source.count(train_anchor) != 1:
        raise RuntimeError("arc_solver TTT augmentation anchor not found")
    return source.replace(train_anchor, train_patch, 1)


def build_notebook() -> tuple[dict, dict[str, bool]]:
    if _sha(PARENT_NOTEBOOK) != PARENT_NOTEBOOK_SHA256:
        raise RuntimeError("parent notebook hash changed")
    if _sha(PARENT_METADATA) != PARENT_METADATA_SHA256:
        raise RuntimeError("parent metadata hash changed")
    notebook = copy.deepcopy(
        json.loads(PARENT_NOTEBOOK.read_text(encoding="utf-8"))
    )
    solver_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith("%%writefile arc_solver.py\n")
    ]
    if len(solver_indices) != 1:
        raise RuntimeError("arc_solver writefile cell not found")
    solver_index = solver_indices[0]
    solver = notebook["cells"][solver_index]
    solver_body = _source(solver).partition("\n")[2]
    patched_body = _patch_solver(solver_body)
    compile(patched_body, "arc_solver.py", "exec")
    solver["source"] = _lines(
        "%%writefile arc_solver.py\n" + patched_body
    )
    loo_module = LOO_SOURCE.read_text(encoding="utf-8")
    compile(loo_module, "arc2_task_loo_training.py", "exec")
    notebook["cells"].insert(
        solver_index,
        _writefile_cell(
            "arc2_task_loo_training.py",
            loo_module,
        ),
    )
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        "parent_notebook_hash": True,
        "parent_metadata_hash": True,
        "loo_module_present": (
            joined.count("%%writefile arc2_task_loo_training.py\n") == 1
        ),
        "loo_import_present": (
            "from arc2_task_loo_training import (" in joined
        ),
        "loo_rows_appended": (
            "append_task_loo_rows(" in joined
            and "build_task_loo_dataset(" in joined
        ),
        "ordinary_ttt_preserved": (
            'train_ds = puzzle_ds.augment(' in joined
        ),
        "attempt1_guard_preserved": (
            'after["attempt_1"] == before["attempt_1"]' in joined
        ),
        "rule_skip_preserved": (
            "skip_file_bound_before_starter" in joined
            or "ARC_SKIP_TASKS_FILE" in joined
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"task-LOO build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict:
    metadata = json.loads(PARENT_METADATA.read_text(encoding="utf-8"))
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
) -> dict:
    output_dir = output_dir.resolve()
    notebook_path = output_dir / NOTEBOOK_NAME
    metadata_path = output_dir / "kernel-metadata.json"
    readme_path = output_dir / "README.md"
    manifest_path = output_dir / "candidate_manifest.json"
    paths = (notebook_path, metadata_path, readme_path, manifest_path)
    if not force and any(path.exists() for path in paths):
        raise RuntimeError(f"output already exists: {output_dir}")
    notebook, checks = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    notebook_path.write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    readme_path.write_text(
        "# ARC2 Koushik Task LOO Object Union Skip\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Parent: `{PARENT_DIR.name}`\n"
        "- Adds leave-one-demonstration-out rows to per-task TTT\n"
        "- Keeps all parent rule, skip and attempt-1 guards\n"
        "- Shadow candidate until local exact-output promotion\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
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
            "notebook_sha256": PARENT_NOTEBOOK_SHA256,
            "metadata_sha256": PARENT_METADATA_SHA256,
        },
        "mechanism": {
            "hold_out_each_visible_demonstration": True,
            "n_augment_per_holdout": 1,
            "ordinary_ttt_rows": 128,
            "attempt1_frozen": True,
        },
        "construction_checks": checks,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "files": {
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
        },
    }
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
