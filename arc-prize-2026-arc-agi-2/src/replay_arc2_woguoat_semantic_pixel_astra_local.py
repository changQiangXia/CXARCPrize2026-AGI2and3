"""Replay the semantic/pixel/Astra finalizer on existing four-task TTT output."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_semantic_pixel_astra"
)
NOTEBOOK = CANDIDATE / "source.ipynb"
LOCAL_WORK = CANDIDATE / "local_work"
SOURCE_INFERENCE = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_pixel_astra"
    / "local_work"
    / "inference_outputs"
)
OUTPUT = LOCAL_WORK / "local_semantic_composite_replay.json"
TASKS = (
    "0934a4d8",
    "36a08778",
    "981571dc",
    "aa4ec2a5",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict) -> str:
    return "".join(cell.get("source", []))


def _prepare_modules() -> None:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    LOCAL_WORK.mkdir(parents=True, exist_ok=True)
    for index in (3, 4, 5, 6, 7, 9, 10, 11, 12):
        source = _source(notebook["cells"][index])
        first, body = source.split("\n", 1)
        prefix = "%%writefile "
        if not first.startswith(prefix):
            raise RuntimeError(f"cell {index} lacks writefile marker")
        path = LOCAL_WORK / first[len(prefix) :].strip()
        path.write_text(body.rstrip() + "\n", encoding="utf-8")
        compile(body, str(path), "exec")


def _valid_grid(grid) -> bool:
    return (
        isinstance(grid, list)
        and bool(grid)
        and all(isinstance(row, list) and row for row in grid)
        and len({len(row) for row in grid}) == 1
        and 1 <= len(grid) <= 30
        and 1 <= len(grid[0]) <= 30
        and all(
            isinstance(value, int) and 0 <= value <= 9
            for row in grid
            for value in row
        )
    )


def replay() -> dict:
    _prepare_modules()
    if str(LOCAL_WORK) not in sys.path:
        sys.path.insert(0, str(LOCAL_WORK))
    from arc_decoder import ArcDecoder
    from arc_loader import ArcDataset
    from astra_bridge import run_expert
    from horizontal_motion_expert import (
        Abstain as HorizontalAbstain,
        predict_candidates as horizontal_predict_candidates,
    )

    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    data = data.change_keys(list(TASKS), keep_flags=True)
    decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    decoder.load_decoded_results(str(SOURCE_INFERENCE))
    control_selection = decoder.run_selection_algo()
    control = data.get_submission(control_selection)
    semantic = copy.deepcopy(control)
    horizontal_diagnostics = {}
    horizontal_promoted_output_keys = set()
    for task_id, task in data.queries.items():
        try:
            predictions = horizontal_predict_candidates(task)
        except HorizontalAbstain as exc:
            horizontal_diagnostics[task_id] = {
                "status": "abstain",
                "reason": str(exc),
            }
            continue
        changed = []
        for index, prediction in enumerate(predictions):
            value = prediction.tolist()
            output = semantic[task_id][index]
            if value in (output["attempt_1"], output["attempt_2"]):
                continue
            output["attempt_2"] = value
            changed.append(index)
            horizontal_promoted_output_keys.add(f"{task_id}:{index}")
        horizontal_diagnostics[task_id] = {
            "status": "promoted" if changed else "already_present",
            "changed_outputs": changed,
        }
    expert_queries = {
        task: data.queries[task] for task in TASKS
    }
    composite, diagnostics = run_expert(
        expert_queries,
        copy.deepcopy(semantic),
        promote=True,
        time_budget_seconds=300,
    )
    promoted_output_keys = {
        key
        for key, info in diagnostics.items()
        if info.get("status") == "promoted_to_attempt_2"
    }
    protected = set(promoted_output_keys) | set(
        horizontal_promoted_output_keys
    )
    pixel_selection = decoder.run_pixel_supermajority_overlay()
    pixel = data.get_submission(pixel_selection)
    for task_id in composite:
        for index, output in enumerate(composite[task_id]):
            key = f"{task_id}:{index}"
            if key in protected:
                continue
            output["attempt_2"] = pixel[task_id][index]["attempt_2"]

    control_units = float(data.validate_submission(control))
    semantic_units = float(data.validate_submission(semantic))
    composite_units = float(data.validate_submission(composite))
    checks = {
        "all_task_rows_present": set(composite) == set(TASKS),
        "output_counts_exact": all(
            len(composite[task]) == len(data.queries[task]["test"])
            for task in TASKS
        ),
        "all_grids_valid": all(
            _valid_grid(output[name])
            for outputs in composite.values()
            for output in outputs
            for name in ("attempt_1", "attempt_2")
        ),
        "attempt1_unchanged": all(
            np.array_equal(
                np.asarray(control[task][index]["attempt_1"]),
                np.asarray(composite[task][index]["attempt_1"]),
            )
            for task in TASKS
            for index in range(len(control[task]))
        ),
        "horizontal_abstains_on_commit_panel": (
            not horizontal_promoted_output_keys
        ),
        "composite_no_regression": composite_units >= control_units,
    }
    return {
        "schema_version": 1,
        "candidate_notebook_sha256": _sha256(NOTEBOOK),
        "source_inference_manifest_sha256": hashlib.sha256(
            "\n".join(
                sorted(
                    f"{path.name}:{_sha256(path)}"
                    for path in SOURCE_INFERENCE.iterdir()
                    if path.is_file()
                )
            ).encode()
        ).hexdigest(),
        "candidate_files": len(
            [path for path in SOURCE_INFERENCE.iterdir() if path.is_file()]
        ),
        "tasks": list(TASKS),
        "score": {
            "control": {
                "task_units": control_units,
                "percentage": 100.0 * control_units / len(TASKS),
            },
            "semantic": {
                "task_units": semantic_units,
                "percentage": 100.0 * semantic_units / len(TASKS),
            },
            "composite": {
                "task_units": composite_units,
                "percentage": 100.0 * composite_units / len(TASKS),
            },
        },
        "horizontal_promoted": sorted(horizontal_promoted_output_keys),
        "astra_promoted": sorted(promoted_output_keys),
        "horizontal_diagnostics": horizontal_diagnostics,
        "astra_diagnostics": diagnostics,
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Replay of existing four-task TTT outputs through the new finalizer. "
            "It validates integration only and does not authorize dev."
        ),
    }


def main() -> None:
    report = replay()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

