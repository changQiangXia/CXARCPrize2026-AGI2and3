"""Build a pure-CPU rule-only ARC2 submission candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_rule_skip_union_candidate import (  # noqa: E402
    VERIFIED_NOTEBOOK,
    _public_module_source,
)


BASE_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "trm_source_cd"
    / "merge_agreement.py"
)
PLUS_SOURCE = ROOT / "src" / "exact_rule_library_plus.py"
EXTENDED_SOURCE = ROOT / "src" / "exact_rule_library_extended.py"
UNION_SOURCE = ROOT / "src" / "exact_rule_library_union_extended.py"
BRIDGE_SOURCE = ROOT / "src" / "arc2_verified_search_bridge.py"
AUDIT = ROOT / "research" / "ARC2_EXTENDED_RULES_AUDIT_20261102.json"
OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_rule_only_object_union"
)
NOTEBOOK_NAME = "candidate_arc2_rule_only_object_union.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-rule-only-object-union"
KERNEL_TITLE = "ARC2 Rule Only Object Union"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _writefile_cell(filename: str, source: str) -> dict[str, Any]:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": _lines(f"%%writefile {filename}\n" + source),
    }


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


RUN_CELL = r'''import json, os

rerun_mode = bool(os.getenv("KAGGLE_IS_COMPETITION_RERUN"))
test_path = (
    "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/"
    "arc-agi_test_challenges.json"
    if rerun_mode
    else "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/"
    "arc-agi_evaluation_challenges.json"
)
if not os.path.exists(test_path):
    test_path = test_path.replace(
        "/kaggle/input/competitions/",
        "/kaggle/input/",
    )
with open(test_path) as f:
    tasks = json.load(f)

import arc2_verified_search_bridge
import exact_rule_library_plus as prefilter_rules

search_queries = {}
for task_id, task in tasks.items():
    covered = True
    for test_case in task["test"]:
        try:
            predictions = prefilter_rules.exact_predictions(
                task,
                test_case["input"],
            )
            groups = {
                json.dumps(grid, separators=(",", ":"))
                for grid in predictions.values()
            }
        except Exception:
            covered = False
            break
        if len(groups) != 1:
            covered = False
            break
    if not covered:
        search_queries[task_id] = task

cache_path = "/kaggle/working/verified_search_predictions.json"
try:
    cache, search_receipt = arc2_verified_search_bridge.build_cache(
        search_queries,
        workers=4,
        max_depth=2,
        time_limit=3.0,
        max_states=20000,
        beam=80,
    )
    search_receipt["search_tasks"] = len(search_queries)
    search_receipt["exact_prefiltered_tasks"] = (
        len(tasks) - len(search_queries)
    )
except Exception as exc:
    cache = {}
    search_receipt = {
        "error": f"{type(exc).__name__}: {exc}",
        "search_tasks": len(search_queries),
    }
with open(cache_path, "w") as f:
    json.dump(cache, f)
os.environ["ARC_VERIFIED_SEARCH_CACHE"] = cache_path
with open("/kaggle/working/verified_search_receipt.json", "w") as f:
    json.dump(search_receipt, f)

import exact_rule_library_union_extended as rule_library

submission = {}
coverage = {}
for task_id, task in tasks.items():
    rows = []
    task_coverage = []
    for test_case in task["test"]:
        fallback = test_case["input"]
        second = fallback
        reasons = []
        try:
            predictions = rule_library.exact_predictions(
                task,
                test_case["input"],
            )
            groups = {}
            for reason, grid in predictions.items():
                key = json.dumps(grid, separators=(",", ":"))
                groups.setdefault(key, {"grid": grid, "reasons": []})[
                    "reasons"
                ].append(reason)
            if len(groups) == 1:
                group = next(iter(groups.values()))
                second = group["grid"]
                reasons = group["reasons"]
                task_coverage.append({
                    "grid": second,
                    "reasons": reasons,
                })
        except Exception:
            second = fallback
        rows.append({
            "attempt_1": fallback,
            "attempt_2": second,
        })
    submission[task_id] = rows
    if task_coverage and len(task_coverage) == len(task["test"]):
        coverage[task_id] = task_coverage

assert set(submission) == set(tasks)
for task_id, task in tasks.items():
    assert len(submission[task_id]) == len(task["test"])
    for row in submission[task_id]:
        for grid in (row["attempt_1"], row["attempt_2"]):
            assert isinstance(grid, list) and grid and isinstance(grid[0], list)
            assert 1 <= len(grid) <= 30 and 1 <= len(grid[0]) <= 30
            assert all(
                len(line) == len(grid[0])
                and all(type(value) is int and 0 <= value <= 9 for value in line)
                for line in grid
            )

with open("/kaggle/working/submission.json", "w") as f:
    json.dump(submission, f)
with open("/kaggle/working/rule_coverage.json", "w") as f:
    json.dump(coverage, f)
with open("submission.json", "w") as f:
    json.dump(submission, f)
print(
    f"[rule-only] tasks={len(submission)} "
    f"covered_tasks={len(coverage)} "
    f"covered_outputs={sum(len(v) for v in coverage.values())} "
    f"search={search_receipt.get('search_tasks', 0)}"
)
'''


def build_notebook() -> tuple[dict, dict[str, bool]]:
    public_notebook = json.loads(
        VERIFIED_NOTEBOOK.read_text(encoding="utf-8")
    )
    primitives = _public_module_source(public_notebook, "primitives2.py")
    solver = _public_module_source(public_notebook, "solver.py")
    cells = [
        _writefile_cell(
            "exact_rule_library.py",
            BASE_SOURCE.read_text(encoding="utf-8"),
        ),
        _writefile_cell(
            "exact_rule_library_plus.py",
            PLUS_SOURCE.read_text(encoding="utf-8"),
        ),
        _writefile_cell(
            "exact_rule_library_extended.py",
            EXTENDED_SOURCE.read_text(encoding="utf-8"),
        ),
        _writefile_cell(
            "exact_rule_library_union_extended.py",
            UNION_SOURCE.read_text(encoding="utf-8"),
        ),
        _writefile_cell("primitives2.py", primitives),
        _writefile_cell("verified_solver.py", solver),
        _writefile_cell(
            "arc2_verified_search_bridge.py",
            BRIDGE_SOURCE.read_text(encoding="utf-8"),
        ),
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(RUN_CELL),
        },
    ]
    notebook = {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "name": "python",
                "version": "3.10",
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    joined = "\n".join(_source(cell) for cell in cells)
    checks = {
        "rule_modules_present": all(
            joined.count(f"%%writefile {name}\n") == 1
            for name in (
                "exact_rule_library.py",
                "exact_rule_library_plus.py",
                "exact_rule_library_extended.py",
                "exact_rule_library_union_extended.py",
                "primitives2.py",
                "verified_solver.py",
                "arc2_verified_search_bridge.py",
            )
        ),
        "run_after_modules": (
            joined.index('import arc2_verified_search_bridge')
            > joined.index('%%writefile arc2_verified_search_bridge.py')
        ),
        "cache_env_bound": (
            'os.environ["ARC_VERIFIED_SEARCH_CACHE"] = cache_path'
            in joined
        ),
        "identity_fallback": (
            'fallback = test_case["input"]' in joined
            and 'second = fallback' in joined
        ),
        "submission_schema_guard": (
            "assert set(submission) == set(tasks)" in joined
            and "assert len(submission[task_id]) == len(task[\"test\"])"
            in joined
        ),
        "no_model_sources": (
            "model_sources" not in joined
            and "enable_gpu" not in joined
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"rule-only build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict:
    return {
        "id": KERNEL_ID,
        "title": KERNEL_TITLE,
        "code_file": NOTEBOOK_NAME,
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": False,
        "enable_tpu": False,
        "enable_internet": False,
        "keywords": [],
        "dataset_sources": [],
        "kernel_sources": [],
        "competition_sources": ["arc-prize-2026-arc-agi-2"],
        "model_sources": [],
    }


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
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    if not audit.get("ok"):
        raise RuntimeError("rule audit must pass")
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
        "# ARC2 Rule-Only Object Union\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Pure CPU, no model weights, no GPU\n"
        "- exact-rule + object-remap + verified-search union\n"
        "- `attempt_1` is the test input\n"
        "- `attempt_2` is the unique union output or the input fallback\n"
        "- test-shaped rule floor: 82 outputs / 76 tasks / 31.6667\n"
        "- Dev/scoring authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "rule_audit_sha256": _sha(AUDIT),
        "rule_floor": {
            "test_shaped_outputs": 82,
            "test_shaped_tasks": 76,
            "task_normalized_floor": 31.666666666666664,
            "wrong": 0,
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
