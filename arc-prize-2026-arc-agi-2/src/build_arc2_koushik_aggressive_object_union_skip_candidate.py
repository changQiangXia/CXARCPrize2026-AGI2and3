"""Build Koushik/Astra object union with rule-covered task skipping."""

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

from src.build_arc2_koushik_aggressive_object_union_candidate import (  # noqa: E402
    EXTENDED_AUDIT,
    build_metadata as build_parent_metadata,
    build_notebook as build_parent_notebook,
)


OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_aggressive_object_union_skip"
)
NOTEBOOK_NAME = (
    "candidate_arc2_koushik_aggressive_object_union_skip.ipynb"
)
KERNEL_ID = "intoxicatinglips/arc2-koushik-astra-object-union-skip"
KERNEL_TITLE = "ARC2 Koushik Astra Object Union Skip"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _patch_starter(source: str) -> str:
    anchor = (
        '    queue = mp.Manager().Queue()\n\n'
        '    for key in sorted(data.keys()):\n'
    )
    if source.count(anchor) != 1:
        raise RuntimeError("starter queue anchor not found")
    replacement = '''    queue = mp.Manager().Queue()

    skipped = set()
    skip_path = os.getenv("ARC_SKIP_TASKS_FILE", "")
    if skip_path and os.path.isfile(skip_path):
        with open(skip_path) as f:
            skipped = set(json.load(f))

    for key in sorted(data.keys()):
        if key in skipped:
            continue
'''
    return source.replace(anchor, replacement, 1)


def _patch_precompute(source: str) -> str:
    anchor = '''print(
    "[verified-search] "
    f"{receipt.get('outputs_with_agreed', 0)} outputs; "
    f"{receipt.get('search_tasks', 0)} searched tasks"
)
'''
    if source.count(anchor) != 1:
        raise RuntimeError("verified-search print anchor not found")
    addition = r'''import exact_rule_library_union_extended as exact_union

rule_skip_tasks = []
rule_coverage = {}
for task_id, task in search_data.queries.items():
    outputs = []
    covered = True
    for test_case in task["test"]:
        try:
            predictions = exact_union.exact_predictions(
                task,
                test_case["input"],
            )
        except Exception:
            covered = False
            break
        groups = {}
        for reason, grid in predictions.items():
            key = json.dumps(grid, separators=(",", ":"))
            groups.setdefault(key, {"grid": grid, "reasons": []})[
                "reasons"
            ].append(reason)
        if len(groups) != 1:
            covered = False
            break
        group = next(iter(groups.values()))
        outputs.append({
            "grid": group["grid"],
            "reasons": group["reasons"],
        })
    if covered:
        rule_skip_tasks.append(task_id)
        rule_coverage[task_id] = outputs

rule_skip_path = "/kaggle/working/rule_skip_tasks.json"
with open(rule_skip_path, "w") as f:
    json.dump(sorted(rule_skip_tasks), f)
with open("/kaggle/working/rule_coverage.json", "w") as f:
    json.dump(rule_coverage, f)
os.environ["ARC_SKIP_TASKS_FILE"] = rule_skip_path
print(
    f"[rule-skip] {len(rule_skip_tasks)}/{len(search_data.queries)} "
    "tasks fully covered by unique exact rules"
)
'''
    return source.replace(anchor, anchor + addition, 1)


def build_notebook() -> tuple[dict, dict[str, bool]]:
    notebook, parent_checks = build_parent_notebook()
    notebook = copy.deepcopy(notebook)
    cells = notebook["cells"]
    runtime_names = {
        "exact_rule_library.py",
        "exact_rule_attempt2_overlay.py",
        "exact_rule_library_plus.py",
        "primitives2.py",
        "verified_solver.py",
        "arc2_verified_search_bridge.py",
        "exact_rule_library_extended.py",
        "exact_rule_library_union_extended.py",
    }
    moved = []
    remaining = []
    for cell in cells:
        source = _source(cell)
        name = None
        if source.startswith("%%writefile "):
            name = source.splitlines()[0].split(maxsplit=1)[1]
        if name in runtime_names:
            moved.append(cell)
            continue
        if (
            "arc2_verified_search_bridge.build_cache(" in source
            and "[verified-search]" in source
        ):
            cell = copy.deepcopy(cell)
            cell["source"] = _lines(_patch_precompute(source))
            moved.append(cell)
            continue
        remaining.append(cell)
    if len(moved) != 9:
        raise RuntimeError(
            f"expected 9 runtime/search cells, found {len(moved)}"
        )
    starter_command_index = next(
        index
        for index, cell in enumerate(remaining)
        if "python starter.py" in _source(cell)
    )
    remaining[
        starter_command_index:starter_command_index
    ] = moved
    notebook["cells"] = remaining
    cells = notebook["cells"]

    starter_indices = [
        index
        for index, cell in enumerate(cells)
        if _source(cell).startswith("%%writefile starter.py\n")
    ]
    if len(starter_indices) != 1:
        raise RuntimeError("starter module cell not found")
    starter = cells[starter_indices[0]]
    starter["source"] = _lines(_patch_starter(_source(starter)))

    joined = "\n".join(_source(cell) for cell in cells)
    command_index = next(
        index
        for index, cell in enumerate(cells)
        if "python starter.py" in _source(cell)
    )
    before_command = "\n".join(
        _source(cell) for cell in cells[:command_index]
    )
    checks = {
        **parent_checks,
        "runtime_cells_moved_before_starter": all(
            name in before_command
            for name in runtime_names
        ),
        "precompute_before_starter": (
            "arc2_verified_search_bridge.build_cache(" in before_command
            and "[rule-skip]" in before_command
        ),
        "skip_file_bound_before_starter": (
            'os.environ["ARC_SKIP_TASKS_FILE"] = rule_skip_path'
            in before_command
        ),
        "starter_filters_skipped_tasks": (
            'os.getenv("ARC_SKIP_TASKS_FILE", "")' in joined
            and "if key in skipped:" in joined
        ),
        "rule_coverage_written": (
            'with open("/kaggle/working/rule_coverage.json", "w")'
            in joined
        ),
        "finalizer_uses_union": (
            "import exact_rule_library_union_extended as "
            "exact_rule_library" in joined
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"Koushik skip build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict:
    metadata = build_parent_metadata()
    metadata.update({
        "id": KERNEL_ID,
        "title": KERNEL_TITLE,
        "code_file": NOTEBOOK_NAME,
        "is_private": True,
    })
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
    extended_audit = json.loads(
        EXTENDED_AUDIT.read_text(encoding="utf-8")
    )
    if not extended_audit.get("ok"):
        raise RuntimeError("extended-rule audit must pass")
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
        "# ARC2 Koushik Astra Object Union Skip\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Parent: Koushik Astra object-union finalist\n"
        "- Skips model TTT on fully rule-covered tasks\n"
        "- Static public test-shaped expectation: 76 skipped tasks\n"
        "- `attempt_1` remains frozen\n"
        "- Rules may replace only `attempt_2`\n"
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
            "kaggle_kernels/"
            "candidate_arc2_koushik_aggressive_object_union"
        ),
        "rule_skip": {
            "test_shaped_expected_tasks": 76,
            "test_shaped_expected_outputs": 82,
            "task_fraction": 76 / 240,
            "trigger": (
                "all outputs have one unique exact-rule or allowlisted "
                "verified-search grid"
            ),
            "fallback": "run model normally",
        },
        "extended_rules": {
            "audit_sha256": _sha(EXTENDED_AUDIT),
            "test_shaped": {
                key: extended_audit["test"][key]
                for key in (
                    "unique_exact_outputs",
                    "tasks_with_exact_output",
                    "task_normalized_floor",
                    "wrong",
                )
            },
            "training": {
                key: extended_audit["training"][key]
                for key in (
                    "unique_exact_outputs",
                    "tasks_with_exact_output",
                    "task_normalized_floor",
                    "wrong",
                )
            },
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
    print(json.dumps(
        build(args.output_dir, force=args.force),
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
