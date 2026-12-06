"""Build triple-pass frozen-primary candidate with supplemental exact rules."""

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

from src.build_arc2_triple_pass_frozen_exact_candidate import (  # noqa: E402
    build_metadata as build_parent_metadata,
    build_notebook as build_parent_notebook,
)


PLUS_SOURCE = ROOT / "src" / "exact_rule_library_plus.py"
SUPPLEMENT_AUDIT = (
    ROOT / "research" / "ARC2_EXACT_RULE_SUPPLEMENT_20261101.json"
)
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_triple_pass_frozen_plus"
)
NOTEBOOK_NAME = "candidate_arc2_triple_pass_frozen_plus.ipynb"
KERNEL_ID = (
    "intoxicatinglips/arc2-triple-pass-frozen-primary-exact-plus"
)
KERNEL_TITLE = "ARC2 Triple Pass Frozen Primary Exact Plus"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def build_notebook() -> tuple[dict, dict[str, bool]]:
    notebook, parent_checks = build_parent_notebook()
    notebook = copy.deepcopy(notebook)
    cells = notebook["cells"]
    finalizer_indices = [
        index
        for index, cell in enumerate(cells)
        if "overlay_frozen_primary(" in _source(cell)
        and "overlay_unique_rules(" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError("parent finalizer not found")
    finalizer_index = finalizer_indices[0]
    finalizer = cells[finalizer_index]
    final_source = _source(finalizer).replace(
        "import exact_rule_library\n",
        "import exact_rule_library_plus as exact_rule_library\n",
        1,
    )
    if final_source == _source(finalizer):
        raise RuntimeError("rule library import not found")
    finalizer["source"] = _lines(final_source)
    cells.insert(
        finalizer_index,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(
                "%%writefile exact_rule_library_plus.py\n"
                + PLUS_SOURCE.read_text(encoding="utf-8")
            ),
        },
    )
    joined = "\n".join(_source(cell) for cell in cells)
    checks = {
        **parent_checks,
        "plus_module_present": (
            joined.count("%%writefile exact_rule_library_plus.py\n") == 1
        ),
        "plus_module_before_finalizer": (
            joined.index("%%writefile exact_rule_library_plus.py\n")
            < joined.index("import exact_rule_library_plus as exact_rule_library")
        ),
        "plus_import_active": (
            "import exact_rule_library_plus as exact_rule_library"
            in joined
        ),
        "base_library_still_present": (
            joined.count("%%writefile exact_rule_library.py\n") == 1
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"plus candidate build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict:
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
    supplement = json.loads(
        SUPPLEMENT_AUDIT.read_text(encoding="utf-8")
    )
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
        "# ARC2 Triple-Pass Frozen-Primary Exact Plus\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Parent: triple-pass frozen-primary exact candidate\n"
        "- Adds four color-mapped generic exact rules\n"
        "- Supplemental rules: 10/10 exact on training, 3/3 on test-shaped\n"
        "- Adds two new test-shaped outputs over the base exact rule set\n"
        "- `attempt_1` remains frozen\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "parent_candidate": (
            "kaggle_kernels/candidate_arc2_triple_pass_frozen_exact"
        ),
        "supplemental_rules": {
            "source": str(PLUS_SOURCE),
            "source_sha256": _sha(PLUS_SOURCE),
            "audit": str(SUPPLEMENT_AUDIT),
            "audit_sha256": _sha(SUPPLEMENT_AUDIT),
            "training": supplement["training"],
            "test_shaped": supplement["test_shaped"],
            "claim_boundary": supplement["claim_boundary"],
        },
        "construction_checks": checks,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
    }
    manifest["files"] = {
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
