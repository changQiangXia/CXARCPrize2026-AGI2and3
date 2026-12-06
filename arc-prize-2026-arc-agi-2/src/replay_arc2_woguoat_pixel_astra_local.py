"""Replay the composite finalizer on the local four-task TTT smoke."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = (
    ROOT / "kaggle_kernels" / "arc2_woguoat_triple_pass_pixel_astra"
)
LOCAL_WORK = CANDIDATE / "local_work"
INFERENCE = LOCAL_WORK / "inference_outputs"
OUTPUT = LOCAL_WORK / "local_composite_replay.json"
TASKS = (
    "0934a4d8",
    "36a08778",
    "981571dc",
    "aa4ec2a5",
)
if str(LOCAL_WORK) not in sys.path:
    sys.path.insert(0, str(LOCAL_WORK))

from arc_decoder import ArcDecoder  # noqa: E402
from arc_loader import ArcDataset  # noqa: E402
from astra_bridge import run_expert  # noqa: E402


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _attempts(submission: dict) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    return {
        f"{task}_{index}": (
            np.asarray(output["attempt_1"]),
            np.asarray(output["attempt_2"]),
        )
        for task, outputs in submission.items()
        for index, output in enumerate(outputs)
    }


def _score(data: ArcDataset, submission: dict) -> dict:
    task_units = float(data.validate_submission(submission))
    return {
        "task_units": task_units,
        "percentage": 100.0 * task_units / len(TASKS),
    }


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
    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    data = data.change_keys(list(TASKS), keep_flags=True)
    decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    decoder.load_decoded_results(str(INFERENCE))
    control_selection = decoder.run_selection_algo()
    control = data.get_submission(control_selection)
    pixel_selection = decoder.run_pixel_supermajority_overlay()
    pixel = data.get_submission(pixel_selection)
    expert_queries = {
        task: data.queries[task] for task in TASKS
    }
    composite, diagnostics = run_expert(
        expert_queries,
        copy.deepcopy(control),
        promote=True,
        time_budget_seconds=300,
    )
    promoted_output_keys = {
        key
        for key, info in diagnostics.items()
        if info.get("status") == "promoted_to_attempt_2"
    }
    for task_id in composite:
        for index, output in enumerate(composite[task_id]):
            key = f"{task_id}:{index}"
            if key in promoted_output_keys:
                continue
            output["attempt_2"] = pixel[task_id][index]["attempt_2"]
    control_attempts = _attempts(control)
    pixel_attempts = _attempts(pixel)
    composite_attempts = _attempts(composite)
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
        "control_attempt1_unchanged": all(
            np.array_equal(
                control_attempts[key][0],
                composite_attempts[key][0],
            )
            for key in control_attempts
        ),
        "pixel_attempt1_unchanged": all(
            np.array_equal(
                control_attempts[key][0],
                pixel_attempts[key][0],
            )
            for key in control_attempts
        ),
        "expert_fail_open_shape": set(composite) == set(control),
    }
    report = {
        "schema_version": 1,
        "candidate_notebook_sha256": _sha256(
            CANDIDATE / "source.ipynb"
        ),
        "inference_manifest_sha256": hashlib.sha256(
            "\n".join(
                sorted(
                    f"{path.name}:{_sha256(path)}"
                    for path in INFERENCE.iterdir()
                    if path.is_file()
                )
            ).encode()
        ).hexdigest(),
        "candidate_files": len(
            [path for path in INFERENCE.iterdir() if path.is_file()]
        ),
        "tasks": list(TASKS),
        "score": {
            "control": _score(data, control),
            "pixel": _score(data, pixel),
            "composite": _score(data, composite),
        },
        "promoted": [
            key
            for key, info in diagnostics.items()
            if info.get("status") == "promoted_to_attempt_2"
        ],
        "diagnostics": diagnostics,
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Four-task local integration replay only. It validates output and "
            "finalizer behavior, not hidden score."
        ),
    }
    return report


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
