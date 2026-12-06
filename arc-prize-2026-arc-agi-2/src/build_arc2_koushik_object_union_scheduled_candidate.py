"""Add deterministic cheap-first task ordering to the full Koushik candidate."""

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

from src.build_arc2_koushik_object_union_stable_seed_candidate import (
    OUTPUT_DIR as BASE_OUTPUT_DIR,
    build_notebook as build_base_notebook,
    build_metadata as build_base_metadata,
)
from src.build_arc2_koushik_task_loo_object_union_skip_candidate import (
    _lines,
    _sha,
    _source,
)


OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_object_union_scheduled"
)
NOTEBOOK_NAME = "candidate_arc2_koushik_object_union_scheduled.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-koushik-object-union-scheduled"
KERNEL_TITLE = "ARC2 Koushik Object Union Scheduled"

TASK_ID_DEV_GUARD = (
    "        if not rerun_mode:\n"
    '            if key not in ["0934a4d8", "36a08778", "981571dc", "aa4ec2a5"]:\n'
    "                continue\n"
)
STRUCTURAL_ID_DEV_GUARD = (
    "    expert_task_ids = (\n"
    "        set(data.keys)\n"
    "        if rerun_mode\n"
    "        else {\n"
    '            "0934a4d8",\n'
    '            "36a08778",\n'
    '            "981571dc",\n'
    '            "aa4ec2a5",\n'
    '            "b9e38dc0",\n'
    '            "db695cfb",\n'
    "        }\n"
    "    )\n"
)
DEV_ONLY_TASK_IDS = (
    "0934a4d8",
    "36a08778",
    "981571dc",
    "aa4ec2a5",
    "b9e38dc0",
    "db695cfb",
)


def _patch_starter(source: str) -> str:
    header = "import os\nimport time\nimport json\n"
    if source.count(header) != 1:
        raise RuntimeError("starter import anchor not found")
    helper = (
        header
        + "\n\n"
        + "def _task_cost(task):\n"
        + "    areas = []\n"
        + "    for pair in task.get('train', []):\n"
        + "        for name in ('input', 'output'):\n"
        + "            grid = pair.get(name, [])\n"
        + "            if grid:\n"
        + "                areas.append(len(grid) * len(grid[0]))\n"
        + "    for item in task.get('test', []):\n"
        + "        grid = item.get('input', [])\n"
        + "        if grid:\n"
        + "            areas.append(len(grid) * len(grid[0]))\n"
        + "    return sum(areas)\n"
        + "\n"
    )
    source = source.replace(header, helper, 1)
    old = "    for key in sorted(data.keys()):\n"
    new = (
        "    ordered_keys = sorted(\n"
        "        data.keys(),\n"
        "        key=lambda key: (_task_cost(data[key]), key),\n"
        "    )\n"
        "    for key in ordered_keys:\n"
    )
    if source.count(old) != 1:
        raise RuntimeError("starter loop anchor not found")
    return source.replace(old, new, 1)


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, checks = build_base_notebook()
    notebook = copy.deepcopy(notebook)
    starter_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith("%%writefile starter.py\n")
    ]
    if len(starter_indices) != 1:
        raise RuntimeError("scheduled starter cell not found")
    starter = notebook["cells"][starter_indices[0]]
    body = _source(starter).partition("\n")[2]
    patched = _patch_starter(body)
    compile(patched, "starter.py", "exec")
    starter["source"] = _lines("%%writefile starter.py\n" + patched)
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        **checks,
        "cost_order_present": "_task_cost(data[key])" in patched,
        "task_id_order_removed": source_loop_count(patched) == 0,
        "rule_skip_preserved": "ARC_SKIP_TASKS_FILE" in patched,
        "nonrerun_dev_guards_preserved": (
            joined.count(TASK_ID_DEV_GUARD) == 1
            and joined.count(STRUCTURAL_ID_DEV_GUARD) == 1
        ),
        "no_task_id_dispatch": not any(
            task
            in joined.replace(TASK_ID_DEV_GUARD, "", 1).replace(
                STRUCTURAL_ID_DEV_GUARD, "", 1
            )
            for task in DEV_ONLY_TASK_IDS
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"scheduled build failed: {checks}")
    return notebook, checks


def source_loop_count(source: str) -> int:
    return source.count("    for key in sorted(data.keys()):\n")


def build_metadata() -> dict[str, Any]:
    metadata = build_base_metadata()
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
        "# ARC2 Koushik Object Union Scheduled\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Full Koushik/Astra/V23/exact-rule/object-union candidate\n"
        "- Cheap-first ordering by visible grid area\n"
        "- Stable CRC32 scoring seed and rule skip retained\n"
        "- No remote authorization\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "base_candidate": str(BASE_OUTPUT_DIR),
        "single_treatment": {
            "name": "deterministic_visible_area_cheap_first",
            "model_unchanged": True,
            "ttt_unchanged": True,
            "astra_unchanged": True,
            "rule_union_unchanged": True,
            "rule_skip_unchanged": True,
            "stable_scoring_seed_unchanged": True,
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
            "Ordering changes coverage under a fixed wall-clock budget; no "
            "score is claimed without hidden-runtime evidence."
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
