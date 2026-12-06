"""Build the rule-skip candidate with audited object-remap rules."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_rule_skip_union_candidate import (  # noqa: E402
    build_metadata as build_parent_metadata,
    build_notebook as build_parent_notebook,
)


EXTENDED_SOURCE = ROOT / "src" / "exact_rule_library_extended.py"
UNION_EXTENDED_SOURCE = (
    ROOT / "src" / "exact_rule_library_union_extended.py"
)
AUDIT = ROOT / "research" / "ARC2_EXTENDED_RULES_AUDIT_20261102.json"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_rule_skip_object_remap_union"
)
NOTEBOOK_NAME = "candidate_arc2_rule_skip_object_remap_union.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-rule-skip-object-remap-union"
KERNEL_TITLE = "ARC2 Rule Skip Object Remap Union"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _packed_cell() -> dict[str, Any]:
    payloads = {
        "exact_rule_library_extended.py": base64.b64encode(
            zlib.compress(EXTENDED_SOURCE.read_bytes(), 9)
        ).decode("ascii"),
        "exact_rule_library_union_extended.py": base64.b64encode(
            zlib.compress(UNION_EXTENDED_SOURCE.read_bytes(), 9)
        ).decode("ascii"),
    }
    source = (
        "import base64, zlib\n"
        f"embedded_extended = {payloads!r}\n"
        "for embedded_name, embedded_payload in embedded_extended.items():\n"
        "    with open(embedded_name, 'wb') as embedded_file:\n"
        "        embedded_file.write(zlib.decompress("
        "base64.b64decode(embedded_payload)))\n"
        "print('[extended-rules] materialized', sorted(embedded_extended))\n"
    )
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(source),
    }


def build_notebook() -> tuple[dict, dict[str, bool]]:
    notebook, parent_checks = build_parent_notebook()
    notebook = copy.deepcopy(notebook)
    cells = notebook["cells"]
    precompute_indices = [
        index
        for index, cell in enumerate(cells)
        if "# Compute tasks fully covered by a unique "
        "demonstration-exact rule." in _source(cell)
    ]
    if len(precompute_indices) != 1:
        raise RuntimeError("parent precompute cell not found")
    precompute_index = precompute_indices[0]
    cells.insert(precompute_index, _packed_cell())
    precompute = cells[precompute_index + 1]
    precompute_source = _source(precompute).replace(
        "import exact_rule_library_union as exact_rule_library_plus",
        "import exact_rule_library_union_extended as "
        "exact_rule_library_plus",
        1,
    )
    if precompute_source == _source(precompute):
        raise RuntimeError("parent precompute union import not found")
    precompute["source"] = _lines(precompute_source)

    finalizer_indices = [
        index
        for index, cell in enumerate(cells)
        if "overlay_frozen_primary(" in _source(cell)
        and "overlay_unique_rules(" in _source(cell)
    ]
    if len(finalizer_indices) != 1:
        raise RuntimeError("parent finalizer not found")
    finalizer = cells[finalizer_indices[0]]
    final_source = _source(finalizer).replace(
        "import exact_rule_library_union as exact_rule_library",
        "import exact_rule_library_union_extended as exact_rule_library",
        1,
    )
    if final_source == _source(finalizer):
        raise RuntimeError("parent finalizer union import not found")
    finalizer["source"] = _lines(final_source)

    joined = "\n".join(_source(cell) for cell in cells)
    pass_a_index = next(
        index
        for index, cell in enumerate(cells)
        if "# Pass A" in _source(cell)
    )
    before_pass = "\n".join(
        _source(cell) for cell in cells[:pass_a_index]
    )
    checks = {
        **parent_checks,
        "extended_pack_before_pass_a": (
            "[extended-rules] materialized" in before_pass
        ),
        "extended_source_packed": (
            "exact_rule_library_extended.py" in before_pass
            and "embedded_extended" in before_pass
        ),
        "extended_union_packed": (
            "exact_rule_library_union_extended.py" in before_pass
        ),
        "precompute_uses_extended_union": (
            "import exact_rule_library_union_extended as "
            "exact_rule_library_plus" in before_pass
        ),
        "finalizer_uses_extended_union": (
            "import exact_rule_library_union_extended as "
            "exact_rule_library" in final_source
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"object-remap union build failed: {checks}")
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
    if not AUDIT.is_file():
        raise FileNotFoundError(AUDIT)
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    if not audit.get("ok"):
        raise RuntimeError("extended-rule audit has not passed")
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
        "# ARC2 Rule-Skip Object-Remap Union\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Parent: rule-skip verified-search union\n"
        "- Adds audited object move/recolour signatures\n"
        "- Public test-shaped union: 82 exact outputs / 76 tasks\n"
        "- Task-normalized rule floor: 31.6667\n"
        "- `attempt_1` remains frozen\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    test = audit["test"]
    training = audit["training"]
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "parent_candidate": (
            "kaggle_kernels/candidate_arc2_rule_skip_frozen_union"
        ),
        "extended_rules": {
            "source": str(EXTENDED_SOURCE),
            "source_sha256": _sha(EXTENDED_SOURCE),
            "union_source": str(UNION_EXTENDED_SOURCE),
            "union_source_sha256": _sha(UNION_EXTENDED_SOURCE),
            "audit": str(AUDIT),
            "audit_sha256": _sha(AUDIT),
            "test_shaped": {
                "unique_exact_outputs": test["unique_exact_outputs"],
                "tasks_with_exact_output": test[
                    "tasks_with_exact_output"
                ],
                "task_normalized_floor": test[
                    "task_normalized_floor"
                ],
                "wrong": test["wrong"],
            },
            "training": {
                "unique_exact_outputs": training[
                    "unique_exact_outputs"
                ],
                "tasks_with_exact_output": training[
                    "tasks_with_exact_output"
                ],
                "task_normalized_floor": training[
                    "task_normalized_floor"
                ],
                "wrong": training["wrong"],
            },
        },
        "rule_skip": {
            "test_shaped_fully_covered_tasks": test[
                "tasks_with_exact_output"
            ],
            "test_shaped_covered_outputs": test[
                "unique_exact_outputs"
            ],
            "expected_skipped_fraction": (
                test["tasks_with_exact_output"] / 240
            ),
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
