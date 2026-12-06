"""Build a triple-pass candidate that skips tasks fully covered by exact rules."""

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

from src.build_arc2_triple_pass_frozen_plus_candidate import (  # noqa: E402
    build_metadata as build_parent_metadata,
    build_notebook as build_parent_notebook,
)


OUTPUT_DIR = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_rule_skip_frozen_plus"
)
NOTEBOOK_NAME = "candidate_arc2_rule_skip_frozen_plus.ipynb"
KERNEL_ID = (
    "intoxicatinglips/arc2-rule-skip-frozen-primary-exact-plus"
)
KERNEL_TITLE = "ARC2 Rule Skip Frozen Primary Exact Plus"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


PRECOMPUTE = r'''# Compute tasks fully covered by a unique demonstration-exact rule.
import os, json
from arc_loader import ArcDataset
import exact_rule_library_plus

rule_test_path = ("/kaggle/input/competitions/arc-prize-2026-arc-agi-2/arc-agi_test_challenges.json" if RERUN
                  else "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/arc-agi_evaluation_challenges.json")
if not os.path.exists(rule_test_path):
    rule_test_path = rule_test_path.replace("/kaggle/input/competitions/", "/kaggle/input/")

rule_data = ArcDataset.from_file(rule_test_path)
rule_skip_tasks = []
rule_coverage = {}
for task_id, task in rule_data.queries.items():
    outputs = []
    covered = True
    for test_case in task["test"]:
        try:
            predictions = exact_rule_library_plus.exact_predictions(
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
        outputs.append({"grid": group["grid"], "reasons": group["reasons"]})
    if covered:
        rule_skip_tasks.append(task_id)
        rule_coverage[task_id] = outputs

rule_skip_path = "/kaggle/working/rule_skip_tasks.json"
with open(rule_skip_path, "w") as f:
    json.dump(sorted(rule_skip_tasks), f)
with open("/kaggle/working/rule_coverage.json", "w") as f:
    json.dump(rule_coverage, f)
rule_submission = {}
for task_id, task in rule_data.queries.items():
    rows = []
    coverage = rule_coverage.get(task_id, [])
    for index, test_case in enumerate(task["test"]):
        fallback = test_case["input"]
        second = coverage[index]["grid"] if index < len(coverage) else fallback
        rows.append({"attempt_1": fallback, "attempt_2": second})
    rule_submission[task_id] = rows
with open("/kaggle/working/submission.json", "w") as f:
    json.dump(rule_submission, f)
with open("submission.json", "w") as f:
    json.dump(rule_submission, f)
os.environ["ARC_SKIP_TASKS_FILE"] = rule_skip_path
print(
    f"[rule-skip] {len(rule_skip_tasks)}/{len(rule_data.queries)} tasks "
    f"fully covered by unique exact rules"
)
'''


def _starter_filter(source: str) -> str:
    anchor = '    if args.order == "cheap":\n'
    addition = (
        '    skip_path = os.getenv("ARC_SKIP_TASKS_FILE", "")\n'
        '    if skip_path and os.path.isfile(skip_path):\n'
        '        with open(skip_path) as f:\n'
        '            skipped = set(json.load(f))\n'
        '        before = len(keys)\n'
        '        keys = [k for k in keys if k not in skipped]\n'
        '        print(f"[starter] exact-rule skip: '
        '{before}->{len(keys)} tasks")\n\n'
    )
    if source.count(anchor) != 1:
        raise RuntimeError("starter order anchor not found")
    return source.replace(anchor, addition + anchor, 1)


def _checkpoint_rules(source: str) -> str:
    anchor = "    return sub\n"
    addition = (
        "    try:\n"
        "        with open(\"/kaggle/working/rule_coverage.json\") as f:\n"
        "            rule_coverage = json.load(f)\n"
        "        for task_id, outputs in rule_coverage.items():\n"
        "            if task_id not in sub:\n"
        "                continue\n"
        "            for index, item in enumerate(outputs):\n"
        "                if index >= len(sub[task_id]):\n"
        "                    continue\n"
        "                grid = item.get(\"grid\")\n"
        "                if _ok(grid):\n"
        "                    sub[task_id][index][\"attempt_2\"] = grid\n"
        "    except Exception:\n"
        "        pass\n"
        "    return sub\n"
    )
    if source.count(anchor) != 1:
        raise RuntimeError("checkpoint submission anchor not found")
    return source.replace(anchor, addition, 1)


def build_notebook() -> tuple[dict, dict[str, bool]]:
    notebook, parent_checks = build_parent_notebook()
    notebook = copy.deepcopy(notebook)
    cells = notebook["cells"]

    moved_indices = [
        index
        for index, cell in enumerate(cells)
        if _source(cell).startswith("%%writefile exact_rule_library.py\n")
        or _source(cell).startswith(
            "%%writefile exact_rule_library_plus.py\n"
        )
    ]
    if len(moved_indices) != 2:
        raise RuntimeError(
            f"expected two rule library cells, found {len(moved_indices)}"
        )
    moved_cells = [copy.deepcopy(cells[index]) for index in moved_indices]
    for index in reversed(moved_indices):
        cells.pop(index)

    pass_a_indices = [
        index
        for index, cell in enumerate(cells)
        if "# Pass A" in _source(cell)
    ]
    if len(pass_a_indices) != 1:
        raise RuntimeError("Pass A cell not found")
    pass_a_index = pass_a_indices[0]
    cells[pass_a_index:pass_a_index] = moved_cells + [
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(PRECOMPUTE),
        }
    ]

    starter_indices = [
        index
        for index, cell in enumerate(cells)
        if _source(cell).startswith("%%writefile starter.py\n")
    ]
    if len(starter_indices) != 1:
        raise RuntimeError("starter cell not found")
    starter_cell = cells[starter_indices[0]]
    header, _, body = _source(starter_cell).partition("\n")
    starter_cell["source"] = _lines(
        header + "\n" + _starter_filter(body)
    )

    checkpoint_indices = [
        index
        for index, cell in enumerate(cells)
        if "def _build_submission()" in _source(cell)
    ]
    if len(checkpoint_indices) != 1:
        raise RuntimeError("checkpoint cell not found")
    checkpoint_cell = cells[checkpoint_indices[0]]
    checkpoint_cell["source"] = _lines(
        _checkpoint_rules(_source(checkpoint_cell))
    )

    joined = "\n".join(_source(cell) for cell in cells)
    before_pass = joined.split("# Pass A", 1)[0]
    checks = {
        **parent_checks,
        "rule_base_before_pass_a": (
            "%%writefile exact_rule_library.py\n" in before_pass
        ),
        "rule_plus_before_pass_a": (
            "%%writefile exact_rule_library_plus.py\n" in before_pass
        ),
        "precompute_before_pass_a": (
            "[rule-skip]" in before_pass
            and 'os.environ["ARC_SKIP_TASKS_FILE"] = rule_skip_path'
            in before_pass
        ),
        "precompute_writes_fallback": (
            'with open("/kaggle/working/submission.json", "w")'
            in before_pass
            and 'coverage[index]["grid"]' in before_pass
        ),
        "starter_filters_skip": (
            'os.getenv("ARC_SKIP_TASKS_FILE", "")' in joined
            and "if k not in skipped" in joined
        ),
        "checkpoint_preserves_rules": (
            'open("/kaggle/working/rule_coverage.json")' in joined
            and 'sub[task_id][index]["attempt_2"] = grid' in joined
        ),
        "finalizer_still_has_plus": (
            "import exact_rule_library_plus as exact_rule_library"
            in joined
        ),
        "rule_cells_not_duplicated": (
            joined.count("%%writefile exact_rule_library.py\n") == 1
            and joined.count(
                "%%writefile exact_rule_library_plus.py\n"
            )
            == 1
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"rule-skip build failed: {checks}")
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
        "# ARC2 Rule-Skip Frozen Primary Exact Plus\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        "- Exact-rule coverage: 72 test-shaped outputs across 67 tasks\n"
        "- Fully covered tasks are skipped by A/B/C TTT\n"
        "- Their exact rule answers fill attempt 2\n"
        "- Model-processed tasks keep a frozen primary attempt 1\n"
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
            "kaggle_kernels/candidate_arc2_triple_pass_frozen_plus"
        ),
        "rule_skip": {
            "selection": (
                "skip only when every test output has one unique "
                "demonstration-exact rule grid"
            ),
            "test_shaped_fully_covered_tasks": 67,
            "test_shaped_covered_outputs": 72,
            "expected_skipped_fraction": 67 / 240,
            "scheduler_budget_released": "about 27% of task TTT slots",
            "fallback": "exact-rule attempt 2",
            "claim_boundary": (
                "The skip set is computed from demonstrations and test "
                "inputs only. Public test-shaped rules are 72/72 exact."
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
