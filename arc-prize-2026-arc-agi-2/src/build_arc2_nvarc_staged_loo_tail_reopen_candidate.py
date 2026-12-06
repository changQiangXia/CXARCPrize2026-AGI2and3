"""Reopen Pacer tails for high-support but highly multi-candidate outputs."""

from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_nvarc_staged_loo_rule_union_candidate import (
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
    ROOT / "kaggle_kernels" / "candidate_arc2_nvarc_staged_loo_tail_reopen"
)
NOTEBOOK_NAME = "candidate_arc2_nvarc_staged_loo_tail_reopen.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-nvarc-staged-loo-tail-reopen"
KERNEL_TITLE = "ARC2 NVARC Staged LOO Tail Reopen"


def _patch_scheduler(source: str) -> str:
    old = (
        '    if u["c1"] >= max(6, u["views"] // 2) '
        'and u["c1"] >= 2 * u["c2"] + 2:\n'
        "        return 0.0\n"
    )
    new = (
        '    if (\n'
        '        u["c1"] >= max(6, u["views"] // 2)\n'
        '        and u["c1"] >= 3 * u["c2"] + 2\n'
        '        and u["n_unique"] <= 3\n'
        '    ):\n'
        "        return 0.0\n"
    )
    if source.count(old) != 1:
        raise RuntimeError(
            f"tail settled anchor expected once, found {source.count(old)}"
        )
    return source.replace(old, new, 1)


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, base_checks = build_base_notebook()
    notebook = copy.deepcopy(notebook)
    scheduler_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith("%%writefile arc_sched.py\n")
    ]
    if len(scheduler_indices) != 1:
        raise RuntimeError("tail-reopen scheduler cell not found")
    scheduler = notebook["cells"][scheduler_indices[0]]
    source = _source(scheduler).partition("\n")[2]
    patched = _patch_scheduler(source)
    compile(patched, "arc_sched.py", "exec")
    scheduler["source"] = _lines("%%writefile arc_sched.py\n" + patched)
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    checks = {
        **base_checks,
        "tail_reopen_condition_exact": (
            'u["c1"] >= 3 * u["c2"] + 2' in patched
            and 'u["n_unique"] <= 3' in patched
        ),
        "rule_overlay_preserved": (
            "overlay_unique_rules(" in "\n".join(
                _source(cell) for cell in notebook["cells"]
            )
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"tail-reopen build failed: {checks}")
    return notebook, checks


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
        json.dumps(notebook, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC2 NVARC Staged LOO Tail Reopen\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Source-bound NVARC staged LOO plus exact-rule union\n"
        "- Tail settled gate requires low candidate multiplicity\n"
        "- Exact-rule overlay remains attempt-2-only and fail-open\n"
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
            "name": "reopen_tails_for_high_multiplicity_outputs",
            "settled_requires": {
                "c1": ">= max(6, views/2)",
                "c1": ">= 3*c2+2",
                "n_unique": "<= 3",
            },
            "staged_loo": True,
            "stable_seed": True,
            "rule_union": True,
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
            "Scheduler variant only; local tail and remote runtime evidence "
            "are required before promotion."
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
