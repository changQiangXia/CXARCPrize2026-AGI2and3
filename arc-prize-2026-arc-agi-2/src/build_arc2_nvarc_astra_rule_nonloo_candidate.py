"""Build the non-LOO source-bound Astra/rule safety finalist."""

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

from src.build_arc2_nvarc_staged_loo_astra_rule_candidate import (
    OUTPUT_DIR as STAGED_OUTPUT_DIR,
    build_notebook as build_staged_notebook,
    build_metadata as build_staged_metadata,
)
from src.build_arc2_koushik_task_loo_object_union_skip_candidate import (
    _lines,
    _sha,
    _source,
)


OUTPUT_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_nvarc_astra_rule"
NOTEBOOK_NAME = "candidate_arc2_nvarc_astra_rule.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-nvarc-astra-rule"
KERNEL_TITLE = "ARC2 NVARC Astra Rule"


def _disable_staging(source: str) -> str:
    old = (
        "        if True:\n"
        "            loo_ds = build_task_loo_dataset(\n"
    )
    new = (
        "        if False:\n"
        "            loo_ds = build_task_loo_dataset(\n"
    )
    if source.count(old) != 1:
        raise RuntimeError(
            f"staged activation expected once, found {source.count(old)}"
        )
    return source.replace(old, new, 1)


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook, base_checks = build_staged_notebook()
    notebook = copy.deepcopy(notebook)
    solver_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith("%%writefile arc_solver.py\n")
    ]
    if len(solver_indices) != 1:
        raise RuntimeError("non-LOO solver cell not found")
    solver = notebook["cells"][solver_indices[0]]
    body = _source(solver).partition("\n")[2]
    patched = _disable_staging(body)
    compile(patched, "arc_solver.py", "exec")
    solver["source"] = _lines("%%writefile arc_solver.py\n" + patched)
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        **base_checks,
        "staged_disabled": "        if False:\n            loo_ds =" in patched,
        "astra_preserved": "from astra_bridge import run_expert" in joined,
        "rule_preserved": "from exact_rule_attempt2_overlay import" in joined,
        "stable_seed_preserved": "stable_seed(bk)" in patched,
    }
    if not all(checks.values()):
        raise RuntimeError(f"non-LOO build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict[str, Any]:
    metadata = build_staged_metadata()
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
        "# ARC2 NVARC Astra Rule\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Source-bound NVARC adaptive base\n"
        "- LOO staging disabled after 8-task regression\n"
        "- Astra/D4, structural V23 and exact-rule union retained\n"
        "- All overlays are attempt-2-only and fail-open\n"
        "- No remote authorization\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "base_candidate": str(STAGED_OUTPUT_DIR),
        "mechanism": {
            "staged_loo": False,
            "stable_scoring_seed": True,
            "astra_d4": True,
            "structural_v23": True,
            "exact_rule_union": True,
            "overlay_order": "astra_v23_then_exact_rules",
            "attempt1_frozen": True,
            "overlays_fail_open": True,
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
            "This is the non-regressive source-bound fallback after the "
            "staged confirmation regression. Overlay gains are independently "
            "audited; the combined candidate is not remotely tested."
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
