"""Replay the gated metric/Astra finalizer on existing four-task TTT output."""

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
    / "arc2_woguoat_triple_pass_gated_metric_astra"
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
OUTPUT = LOCAL_WORK / "local_gated_metric_astra_replay.json"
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


def _split_passes(decoded_results: dict) -> tuple[dict, dict]:
    primary = {}
    secondary = {}
    for output_key, samples in decoded_results.items():
        primary_samples = {
            sample_id: sample
            for sample_id, sample in samples.items()
            if ".p2" not in sample_id.split(".out", 1)[0]
        }
        secondary_samples = {
            sample_id: sample
            for sample_id, sample in samples.items()
            if ".p2" in sample_id.split(".out", 1)[0]
        }
        if primary_samples:
            primary[output_key] = primary_samples
        if secondary_samples:
            secondary[output_key] = secondary_samples
    return primary, secondary


def replay() -> dict:
    _prepare_modules()
    if str(LOCAL_WORK) not in sys.path:
        sys.path.insert(0, str(LOCAL_WORK))
    from arc2_metric_consensus import select_output
    from arc_decoder import ArcDecoder
    from arc_loader import ArcDataset
    from astra_bridge import run_expert

    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    data = data.change_keys(list(TASKS), keep_flags=True)
    decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    decoder.load_decoded_results(str(SOURCE_INFERENCE))
    base_results = {
        key: {
            sample_id: sample
            for sample_id, sample in samples.items()
            if ".x" not in sample_id.split(".out", 1)[0]
        }
        for key, samples in decoder.decoded_results.items()
    }
    base_decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    base_decoder.decoded_results = base_results
    control_selection = base_decoder.run_selection_algo()
    control = data.get_submission(control_selection)
    primary, secondary = _split_passes(decoder.decoded_results)
    metric_selection = {}
    metric_diagnostics = {}
    for key in decoder.decoded_results:
        task, index_text = key.rsplit("_", 1)
        index = int(index_text)
        attempt1 = np.asarray(control[task][index]["attempt_1"])
        attempt2 = np.asarray(control[task][index]["attempt_2"])
        selected, diagnostics = select_output(
            pass_a=primary.get(key, {}),
            pass_b=secondary.get(key, {}),
            attempt1=attempt1,
            attempt2=attempt2,
        )
        metric_selection[key] = selected
        metric_diagnostics[key] = diagnostics
    metric = data.get_submission(metric_selection)
    for task in TASKS:
        for index, source_output in enumerate(control[task]):
            metric[task][index]["attempt_1"] = source_output["attempt_1"]
            key = f"{task}_{index}"
            if key not in metric_selection:
                metric[task][index]["attempt_2"] = source_output["attempt_2"]
    composite, expert_diagnostics = run_expert(
        {task: data.queries[task] for task in TASKS},
        copy.deepcopy(metric),
        promote=True,
        time_budget_seconds=300,
    )
    control_units = float(data.validate_submission(control))
    metric_units = float(data.validate_submission(metric))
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
            "metric": {
                "task_units": metric_units,
                "percentage": 100.0 * metric_units / len(TASKS),
            },
            "composite": {
                "task_units": composite_units,
                "percentage": 100.0 * composite_units / len(TASKS),
            },
        },
        "metric_diagnostics": metric_diagnostics,
        "astra_diagnostics": expert_diagnostics,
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
