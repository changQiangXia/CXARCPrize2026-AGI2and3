"""Build a dev-only connector activation diagnostic."""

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

from src.build_arc2_koushik_object_union_connector_candidate import (
    NOTEBOOK_NAME as BASE_NOTEBOOK_NAME,
    OUTPUT_DIR as BASE_OUTPUT_DIR,
)
from src.build_arc2_koushik_task_loo_object_union_skip_candidate import (
    _lines,
    _sha,
    _source,
)


OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_connector_dev_diagnostic"
)
NOTEBOOK_NAME = "candidate_arc2_connector_dev_diagnostic.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-connector-dev-diagnostic"
KERNEL_TITLE = "ARC2 Connector Dev Diagnostic"
DEBUG_TASKS = ("cbebaa4b",)


def _replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, found {count}")
    return source.replace(old, new, 1)


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    base_path = BASE_OUTPUT_DIR / BASE_NOTEBOOK_NAME
    notebook = copy.deepcopy(
        json.loads(base_path.read_text(encoding="utf-8"))
    )
    starter_indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith("%%writefile starter.py\n")
    ]
    if len(starter_indices) != 1:
        raise RuntimeError("production starter cell not found")
    starter = notebook["cells"][starter_indices[0]]
    body = _source(starter).partition("\n")[2]
    old = (
        '            if key not in ["0934a4d8", "36a08778", '
        '"981571dc", "aa4ec2a5"]:\n'
    )
    new = '            if key not in ["cbebaa4b"]:\n'
    body = _replace_once(body, old, new, "dev task guard")
    compile(body, "starter.py", "exec")
    starter["source"] = _lines("%%writefile starter.py\n" + body)
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        "production_connector_module_present": (
            joined.count("%%writefile connector_assembly_expert.py\n") == 1
        ),
        "diagnostic_task_exact": 'if key not in ["cbebaa4b"]:' in joined,
        "default_dev_tasks_removed_from_starter": all(
            task not in body
            for task in ("0934a4d8", "36a08778", "981571dc", "aa4ec2a5")
        ),
        "connector_attempt1_guard": (
            'before["attempt_1"] == after["attempt_1"]' in joined
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"diagnostic build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(
        (BASE_OUTPUT_DIR / "kernel-metadata.json").read_text(
            encoding="utf-8"
        )
    )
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
        "# ARC2 Connector Dev Diagnostic\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Dev-only activation check on `cbebaa4b`\n"
        "- Production candidate remains unchanged\n"
        "- No remote authorization in this package\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "diagnostic_only": True,
        "debug_tasks": list(DEBUG_TASKS),
        "production_candidate": str(BASE_OUTPUT_DIR),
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
        },
        "claim_boundary": (
            "This package changes only the non-rerun debug task list to make "
            "the connector expert observable in a short dev run."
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
