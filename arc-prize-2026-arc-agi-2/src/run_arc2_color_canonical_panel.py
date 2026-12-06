"""Run a task-wide color-canonicalized ARC2 TTT screen.

The default panel contains every public output where the incumbent produced
two identical wrong attempts. A canonical-view candidate may replace only the
duplicate second attempt, which makes the merge exact-match lossless by
construction: if the duplicated first attempt is correct, it remains intact.
"""

from __future__ import annotations

import argparse
import bz2
import json
import os
import pickle
import queue
import shutil
import subprocess
import sys
import time
from copy import deepcopy
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from arc2_color_canonicalization import remap_grid, transform_tasks  # noqa: E402
from reproduce_arc2_koushik_v1_local_single import (  # noqa: E402
    CONTROL_NOTEBOOK,
    DEFAULT_MODEL,
    TREATMENT_NOTEBOOK,
    _modules,
    _patch_finalizer,
    _patch_solver,
    _source,
)


DEFAULT_TASKS = (
    "4e34c42c",
    "5961cc34",
    "abc82100",
    "f560132c",
)
DEFAULT_WORK = ROOT / "research" / "arc2_color_canonical_duplicate_screen_20261101"
DEFAULT_BASELINE = ROOT / "research" / "submission_local_astra.json"
DEFAULT_OUTPUT = ROOT / "research" / "ARC2_COLOR_CANONICAL_SCREEN_20261101.json"


def _grid_key(grid: Any) -> tuple[tuple[int, ...], ...]:
    array = np.asarray(grid, dtype=int)
    return tuple(tuple(int(value) for value in row) for row in array)


def _exact_any(row: dict[str, Any], truth: Any) -> bool:
    target = np.asarray(truth, dtype=int)
    return any(
        np.array_equal(np.asarray(row[name], dtype=int), target)
        for name in ("attempt_1", "attempt_2")
    )


def _score(
    selected: dict[str, Any],
    solutions: dict[str, Any],
) -> tuple[float, dict[str, bool]]:
    units = 0.0
    solved: dict[str, bool] = {}
    for task_id, truths in solutions.items():
        hits = 0
        for index, truth in enumerate(truths):
            hit = _exact_any(selected[task_id][index], truth)
            solved[f"{task_id}_{index}"] = hit
            hits += int(hit)
        units += hits / len(truths)
    return 100.0 * units / len(solutions), solved


def _check_gpu_idle() -> None:
    result = subprocess.run(
        [
            "nvidia-smi",
            "--query-compute-apps=pid",
            "--format=csv,noheader,nounits",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    active = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if active:
        raise RuntimeError(f"refusing to start while GPU PIDs are active: {active}")


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _find_finalizer_cell(notebook: Path) -> str:
    cells = _load(notebook)["cells"]
    matches = [
        _source(cell)
        for cell in cells
        if "decoder.load_decoded_results" in _source(cell)
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected one finalizer cell, found {len(matches)}")
    return matches[0]


def _invert_candidates(
    source_dir: Path,
    destination_dir: Path,
    inverse: dict[int, int],
) -> list[str]:
    destination_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for path in sorted(source_dir.iterdir()):
        if not path.is_file() or path.name.endswith(".tmp"):
            continue
        with bz2.BZ2File(path, "rb") as handle:
            records = pickle.load(handle)
        converted = []
        for record in records:
            item = deepcopy(record)
            item["solution"] = np.asarray(
                remap_grid(record["solution"], inverse),
                dtype=int,
            )
            converted.append(item)
        target = destination_dir / path.name
        with bz2.BZ2File(target, "wb") as handle:
            pickle.dump(converted, handle)
        written.append(path.name)
    return written


def _candidate_oracle(
    candidate_dir: Path,
    solutions: dict[str, Any],
) -> tuple[list[str], dict[str, dict[str, Any]]]:
    candidates: dict[str, dict[tuple[tuple[int, ...], ...], Any]] = {}
    for path in sorted(candidate_dir.iterdir()):
        if not path.is_file() or path.name.endswith(".tmp"):
            continue
        base = path.name.split(".")[0]
        with bz2.BZ2File(path, "rb") as handle:
            records = pickle.load(handle)
        bucket = candidates.setdefault(base, {})
        for record in records:
            bucket[_grid_key(record["solution"])] = record["solution"]

    solved = []
    coverage = {}
    for task_id, truths in solutions.items():
        for index, truth in enumerate(truths):
            key = f"{task_id}_{index}"
            truth_key = _grid_key(truth)
            if truth_key in candidates.get(key, {}):
                solved.append(key)
            used = list(candidates.get(key, {}))
            coverage[key] = {
                "candidate_count": len(used),
                "best_shape_match": any(
                    np.asarray(candidate).shape == np.asarray(truth).shape
                    for candidate in candidates.get(key, {}).values()
                ),
            }
    return solved, coverage


def _safe_merge(
    baseline: dict[str, Any],
    canonical: dict[str, Any],
    task_ids: list[str],
    covered_outputs: set[str],
) -> tuple[dict[str, Any], list[str]]:
    merged = deepcopy(baseline)
    activated = []
    for task_id in task_ids:
        for index in range(len(merged[task_id])):
            output_key = f"{task_id}_{index}"
            if output_key not in covered_outputs:
                continue
            row = merged[task_id][index]
            if row["attempt_1"] != row["attempt_2"]:
                continue
            canonical_row = canonical[task_id][index]
            replacement = None
            for name in ("attempt_1", "attempt_2"):
                if canonical_row[name] != row["attempt_1"]:
                    replacement = canonical_row[name]
                    break
            if replacement is not None:
                row["attempt_2"] = replacement
                activated.append(f"{task_id}_{index}")
    return merged, activated


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--tasks",
        default=",".join(DEFAULT_TASKS),
        help="comma-separated evaluation task IDs",
    )
    parser.add_argument("--minutes", type=int, default=90)
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument(
        "--postprocess-only",
        action="store_true",
        help="reuse completed canonical_outputs without model inference",
    )
    args = parser.parse_args()

    task_ids = [item.strip() for item in args.tasks.split(",") if item.strip()]
    if not task_ids or len(task_ids) != len(set(task_ids)):
        raise SystemExit("task list must be non-empty and unique")

    work = args.work_dir.resolve()
    if (
        work.exists()
        and any(work.iterdir())
        and not args.postprocess_only
    ):
        raise SystemExit(f"refusing to overwrite non-empty work directory: {work}")
    work.mkdir(parents=True, exist_ok=True)

    challenge_path = ROOT / "input" / "arc-agi_evaluation_challenges.json"
    solution_path = ROOT / "input" / "arc-agi_evaluation_solutions.json"
    challenges = _load(challenge_path)
    solutions = _load(solution_path)
    missing = [task_id for task_id in task_ids if task_id not in challenges]
    if missing:
        raise SystemExit(f"unknown task IDs: {missing}")
    if missing := [task_id for task_id in task_ids if task_id not in solutions]:
        raise SystemExit(f"tasks without public solutions: {missing}")

    subset = {task_id: challenges[task_id] for task_id in task_ids}
    subset_solutions = {task_id: solutions[task_id] for task_id in task_ids}
    canonical_subset, color_manifest = transform_tasks(subset, task_ids)
    original_path = work / "original_challenges.json"
    canonical_path = work / "canonical_challenges.json"
    canonical_solution_path = work / "canonical_solutions.json"
    original_solution_path = work / "original_solutions.json"
    _write(original_path, subset)
    _write(canonical_path, canonical_subset)
    _write(
        canonical_solution_path,
        {
            task_id: [
                remap_grid(
                    truth,
                    {
                        canonical: source
                        for canonical, source in enumerate(
                            color_manifest["tasks"][task_id][
                                "source_to_canonical"
                            ]
                        )
                    },
                )
                for truth in subset_solutions[task_id]
            ]
            for task_id in task_ids
        },
    )
    _write(original_solution_path, subset_solutions)
    _write(work / "color_manifest.json", color_manifest)

    preparation = {
        "schema_version": 1,
        "tasks": task_ids,
        "outputs": sum(len(subset[task_id]["test"]) for task_id in task_ids),
        "identity_tasks": color_manifest["identity_tasks"],
        "reordered_tasks": color_manifest["reordered_tasks"],
    }
    _write(work / "preparation.json", preparation)
    if args.prepare_only:
        print(json.dumps(preparation, indent=2))
        return

    canonical_outputs = work / "canonical_outputs"
    original_outputs = work / "original_outputs"
    started = time.time()
    if args.postprocess_only:
        if not canonical_outputs.is_dir() or not any(canonical_outputs.iterdir()):
            raise SystemExit(
                f"postprocess-only found no candidates: {canonical_outputs}"
            )
        original_outputs.mkdir(parents=True, exist_ok=True)
    else:
        _check_gpu_idle()
        model_dir = args.model_dir.resolve()
        if not (model_dir / "config.json").is_file():
            raise SystemExit(f"missing local model: {model_dir}")
        canonical_outputs.mkdir()
        original_outputs.mkdir()

        control_modules = _modules(CONTROL_NOTEBOOK)
        for name in ("arc_loader.py", "arc_decoder.py", "starter.py"):
            (work / name).write_text(control_modules[name], encoding="utf-8")
        solver_source = _patch_solver(
            control_modules["arc_solver.py"],
            model_dir=model_dir,
            test_path=canonical_path,
            output_dir=canonical_outputs,
        )
        (work / "arc_solver.py").write_text(solver_source, encoding="utf-8")

        os.chdir(work)
        sys.path.insert(0, str(work))
        os.environ.update(
            {
                "CUDA_VISIBLE_DEVICES": "0",
                "ARC_REPRO_MODEL": str(model_dir),
                "ARC_REPRO_TEST": str(canonical_path),
                "ARC_REPRO_OUT": str(canonical_outputs),
                "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "UNSLOTH_DISABLE_STATISTICS": "1",
                "OMP_NUM_THREADS": "12",
            }
        )
        os.environ.pop("KAGGLE_IS_COMPETITION_RERUN", None)

        import torch

        torch.set_default_device("cpu")
        from arc_solver import worker

        task_queue: queue.Queue[str | None] = queue.Queue()
        for task_id in task_ids:
            task_queue.put(task_id)
        task_queue.put(None)
        worker(0, task_queue, started + args.minutes * 60)

    os.chdir(work)
    if str(work) not in sys.path:
        sys.path.insert(0, str(work))
    control_modules = _modules(CONTROL_NOTEBOOK)
    for name in ("arc_loader.py", "arc_decoder.py", "starter.py"):
        (work / name).write_text(control_modules[name], encoding="utf-8")

    inverses = {
        task_id: {
            canonical: source
            for canonical, source in enumerate(
                color_manifest["tasks"][task_id]["canonical_to_source"]
            )
        }
        for task_id in task_ids
    }
    written = []
    for task_id in task_ids:
        task_files = [
            path
            for path in canonical_outputs.iterdir()
            if path.is_file() and path.name.split(".")[0].startswith(f"{task_id}_")
        ]
        if not task_files:
            continue
        task_dir = work / "canonical_outputs_by_task" / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        for path in task_files:
            shutil.copy2(path, task_dir / path.name)
        written.extend(
            _invert_candidates(
                task_dir,
                original_outputs,
                inverses[task_id],
            )
        )

    treatment_modules = _modules(TREATMENT_NOTEBOOK)
    for name in ("arc2_d4_tools.py", "candidate_solver.py", "astra_bridge.py"):
        (work / name).write_text(treatment_modules[name], encoding="utf-8")
    finalizer = _patch_finalizer(
        _find_finalizer_cell(TREATMENT_NOTEBOOK),
        test_path=original_path,
        solution_path=original_solution_path,
        output_dir=original_outputs,
    )
    namespace = {"__name__": "arc2_color_canonical_finalizer"}
    exec(compile(finalizer, "<color-canonical-finalizer>", "exec"), namespace)
    canonical_selected = _load(work / "submission.json")

    baseline_all = _load(args.baseline)
    baseline = {task_id: baseline_all[task_id] for task_id in task_ids}
    oracle, candidate_coverage = _candidate_oracle(
        original_outputs,
        subset_solutions,
    )
    covered_outputs = {
        key
        for key, item in candidate_coverage.items()
        if item["candidate_count"] > 0
    }
    merged, activated = _safe_merge(
        baseline,
        canonical_selected,
        task_ids,
        covered_outputs,
    )
    base_score, base_solved = _score(baseline, subset_solutions)
    canonical_score, canonical_solved = _score(
        canonical_selected, subset_solutions
    )
    merged_score, merged_solved = _score(merged, subset_solutions)
    report = {
        "schema_version": 1,
        "method": "task_wide_frequency_ranked_color_permutation",
        "tasks": task_ids,
        "outputs": preparation["outputs"],
        "elapsed_seconds": time.time() - started,
        "minutes_budget": args.minutes,
        "identity_tasks": color_manifest["identity_tasks"],
        "reordered_tasks": color_manifest["reordered_tasks"],
        "candidate_files_written": len(written),
        "candidate_oracle": oracle,
        "candidate_coverage": candidate_coverage,
        "control": {
            "score": base_score,
            "solved": sorted(key for key, hit in base_solved.items() if hit),
        },
        "canonical_selected": {
            "score": canonical_score,
            "solved": sorted(
                key for key, hit in canonical_solved.items() if hit
            ),
        },
        "safe_duplicate_merge": {
            "score": merged_score,
            "delta_vs_control": merged_score - base_score,
            "activated": activated,
            "gained": sorted(
                key
                for key, hit in merged_solved.items()
                if hit and not base_solved[key]
            ),
            "lost": sorted(
                key
                for key, hit in base_solved.items()
                if hit and not merged_solved[key]
            ),
            "attempt_1_unchanged": all(
                merged[task_id][index]["attempt_1"]
                == baseline[task_id][index]["attempt_1"]
                for task_id in task_ids
                for index in range(len(baseline[task_id]))
            ),
        },
        "decision": (
            "advance_canonical_duplicate_filler"
            if merged_score > base_score
            and all(
                hit or not base_solved[key]
                for key, hit in merged_solved.items()
            )
            else "reject_canonical_duplicate_filler"
        ),
        "claim_boundary": (
            "Fixed public panel of outputs where the incumbent emitted two "
            "identical wrong attempts. Public answers score post-prediction "
            "only; this is not a hidden-test estimate."
        ),
    }
    _write(args.output, report)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
