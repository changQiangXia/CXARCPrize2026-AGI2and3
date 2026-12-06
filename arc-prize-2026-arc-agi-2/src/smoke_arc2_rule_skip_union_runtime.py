"""Execute the final candidate precompute cell end-to-end on local test inputs."""

from __future__ import annotations

import argparse
import ast
import base64
import json
import os
import shutil
import sys
import time
import zlib
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_rule_skip_object_remap_union"
    / "candidate_arc2_rule_skip_object_remap_union.ipynb"
)
DEFAULT_WORKDIR = Path(
    "/root/arc2_artifacts/runtime_smoke/"
    "arc2_rule_skip_object_remap_union"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_RULE_SKIP_RUNTIME_SMOKE_20261102.json"
)


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _packed_modules(source: str) -> dict[str, str]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    result = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        names = {
            target.id
            for target in node.targets
            if isinstance(target, ast.Name)
        }
        if not names.intersection(
            {"embedded_extended", "embedded_runtime"}
        ):
            continue
        payload = ast.literal_eval(node.value)
        result.update(
            {
                name: zlib.decompress(
                    base64.b64decode(encoded)
                ).decode("utf-8")
                for name, encoded in payload.items()
            }
        )
    return result


def _materialize(notebook: dict, workdir: Path) -> list[str]:
    written = []
    for cell in notebook["cells"]:
        source = _source(cell)
        if source.startswith("%%writefile "):
            header, _, body = source.partition("\n")
            name = header.split(maxsplit=1)[1]
            target = workdir / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body, encoding="utf-8")
            written.append(name)
        for name, body in _packed_modules(source).items():
            target = workdir / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body, encoding="utf-8")
            written.append(name)
    return sorted(set(written))


def _precompute_cell(notebook: dict) -> str:
    matches = [
        _source(cell)
        for cell in notebook["cells"]
        if "# Compute tasks fully covered by a unique "
        "demonstration-exact rule." in _source(cell)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one precompute cell, found {len(matches)}"
        )
    return matches[0]


def _rewrite_paths(source: str, workdir: Path) -> str:
    source = source.replace(
        "/kaggle/input/competitions/"
        "arc-prize-2026-arc-agi-2/",
        str(ROOT / "input") + "/",
    )
    source = source.replace(
        "/kaggle/input/arc-prize-2026-arc-agi-2/",
        str(ROOT / "input") + "/",
    )
    source = source.replace(
        "/kaggle/working/",
        str(workdir) + "/",
    )
    return source


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--notebook", type=Path, default=DEFAULT_NOTEBOOK)
    parser.add_argument("--workdir", type=Path, default=DEFAULT_WORKDIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()

    if args.workdir.exists():
        if not args.reset:
            raise SystemExit(
                f"workdir exists; pass --reset: {args.workdir}"
            )
        shutil.rmtree(args.workdir)
    args.workdir.mkdir(parents=True)

    notebook = json.loads(
        args.notebook.read_text(encoding="utf-8")
    )
    modules = _materialize(notebook, args.workdir)
    started = time.time()
    previous_cwd = Path.cwd()
    previous_path = list(sys.path)
    os.chdir(args.workdir)
    sys.path.insert(0, str(args.workdir))
    try:
        source = _rewrite_paths(
            _precompute_cell(notebook),
            args.workdir,
        )
        exec(compile(source, "<candidate-precompute>", "exec"), {
            "RERUN": True,
            "__name__": "__candidate_precompute__",
        })
    finally:
        sys.path[:] = previous_path
        os.chdir(previous_cwd)

    skip_tasks = json.loads(
        (args.workdir / "rule_skip_tasks.json").read_text()
    )
    coverage = json.loads(
        (args.workdir / "rule_coverage.json").read_text()
    )
    search_cache = json.loads(
        (args.workdir / "verified_search_predictions.json").read_text()
    )
    receipt = json.loads(
        (args.workdir / "verified_search_receipt.json").read_text()
    )
    challenges = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text()
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_training_solutions.json").read_text()
    )
    exact_tasks = 0
    exact_outputs = 0
    wrong = []
    verified_reason_outputs = 0
    for task_id, outputs in coverage.items():
        task_exact = True
        for index, item in enumerate(outputs):
            truth = solutions[task_id][index]
            exact = np.array_equal(
                np.asarray(item["grid"]),
                np.asarray(truth),
            )
            exact_outputs += int(exact)
            task_exact = task_exact and exact
            if not exact:
                wrong.append(f"{task_id}_{index}")
            if any(
                reason.startswith("verified_search:")
                for reason in item["reasons"]
            ):
                verified_reason_outputs += 1
        exact_tasks += int(task_exact)
    checks = {
        "task_count_exact": len(skip_tasks) == 76,
        "covered_output_count_exact": exact_outputs == 82,
        "covered_task_count_exact": exact_tasks == 76,
        "wrong_zero": not wrong,
        "search_cache_nonempty": bool(search_cache),
        "search_receipt_no_error": "error" not in receipt,
        "verified_reason_present": verified_reason_outputs > 0,
        "all_tasks_present": set(skip_tasks) <= set(challenges),
    }
    report = {
        "schema_version": 1,
        "created_at_utc": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ",
            time.gmtime(),
        ),
        "notebook": str(args.notebook),
        "workdir": str(args.workdir),
        "modules": modules,
        "search_receipt": receipt,
        "search_cache_entries": len(search_cache),
        "skip_tasks": len(skip_tasks),
        "covered_outputs": exact_outputs,
        "fully_covered_tasks": exact_tasks,
        "verified_reason_outputs": verified_reason_outputs,
        "wrong": wrong,
        "checks": checks,
        "ok": all(checks.values()),
        "elapsed_seconds": time.time() - started,
        "claim_boundary": (
            "Actual local execution of the final precompute cell on provided "
            "test-shaped inputs. Labels are opened only after prediction."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
