"""Run and audit the gated metric/Astra candidate on four local TTT tasks."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from collections import defaultdict

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_gated_metric_astra"
)
NOTEBOOK = CANDIDATE / "source.ipynb"
LOCAL_WORK = CANDIDATE / "local_work"
OUTPUT = LOCAL_WORK / "local_gated_metric_astra_smoke.json"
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


def prepare() -> dict:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    LOCAL_WORK.mkdir(parents=True, exist_ok=True)
    written = []
    for index in (3, 4, 5, 6, 7, 9, 10, 11, 12):
        source = _source(notebook["cells"][index])
        first, body = source.split("\n", 1)
        prefix = "%%writefile "
        if not first.startswith(prefix):
            raise RuntimeError(f"cell {index} lacks writefile marker")
        path = LOCAL_WORK / first[len(prefix) :].strip()
        path.write_text(body.rstrip() + "\n", encoding="utf-8")
        compile(body, str(path), "exec")
        written.append(str(path))
    return {
        "notebook_sha256": _sha256(NOTEBOOK),
        "files": written,
    }


def run(minutes: int) -> dict:
    prepared = prepare()
    output_dir = LOCAL_WORK / "inference_outputs_smoke"
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise RuntimeError("smoke output directory is not empty")
    flags = LOCAL_WORK / "flags_smoke"
    flags.mkdir(parents=True, exist_ok=True)
    telemetry = LOCAL_WORK / "telemetry_smoke.jsonl"
    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_COMMIT_TASKS": ",".join(TASKS),
            "ARC_TEST_PATH": str(
                ROOT / "input" / "arc-agi_evaluation_challenges.json"
            ),
            "ARC_MODEL_PATH": str(
                ROOT / "models" / "qwen3_4b_grids15_sft139"
            ),
            "ARC_OUT_DIR": str(output_dir),
            "ARC_TELEMETRY": str(telemetry),
            "ARC_FLAG_DIR": str(flags),
            "ARC_BENCH": "0",
            "OMP_NUM_THREADS": "12",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1",
            "UNSLOTH_DISABLE_STATISTICS": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        }
    )
    env.pop("KAGGLE_IS_COMPETITION_RERUN", None)
    result = subprocess.run(
        [
            sys.executable,
            str(LOCAL_WORK / "starter.py"),
            "--end-time",
            str(time.time() + minutes * 60),
        ],
        cwd=LOCAL_WORK,
        env=env,
        check=True,
    )
    return {
        **prepared,
        "returncode": result.returncode,
        "candidate_files": len(
            [path for path in output_dir.iterdir() if path.is_file()]
        ),
    }


def _decoder_module():
    spec = importlib.util.spec_from_file_location(
        "gated_metric_astra_smoke_decoder",
        LOCAL_WORK / "arc_decoder.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load decoder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


def audit() -> dict:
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
    output_dir = LOCAL_WORK / "inference_outputs_smoke"
    decoder.load_decoded_results(str(output_dir))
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
        json.loads(json.dumps(metric)),
        promote=True,
        time_budget_seconds=300,
    )
    control_units = float(data.validate_submission(control))
    metric_units = float(data.validate_submission(metric))
    composite_units = float(data.validate_submission(composite))
    telemetry_path = LOCAL_WORK / "telemetry_smoke.jsonl"
    telemetry = []
    if telemetry_path.is_file():
        telemetry = [
            json.loads(line)
            for line in telemetry_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    timed_out_tasks = sorted(
        {
            row["task"]
            for row in telemetry
            if row.get("timed_out")
        }
    )
    extra_view_files = [
        path
        for path in output_dir.iterdir()
        if ".x" in path.name
    ]
    telemetry_present = telemetry_path.is_file() and bool(telemetry)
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
        "composite_gain_positive": composite_units > control_units,
        "extra_views_triggered": bool(extra_view_files),
        "telemetry_present": telemetry_present,
        "no_budget_timeouts": not timed_out_tasks,
    }
    return {
        "schema_version": 1,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "candidate_notebook_sha256": _sha256(NOTEBOOK),
        "candidate_files": len(
            [path for path in output_dir.iterdir() if path.is_file()]
        ),
        "extra_view_files": len(extra_view_files),
        "timed_out_tasks": timed_out_tasks,
        "score": {
            "control": control_units,
            "metric": metric_units,
            "composite": composite_units,
        },
        "metric_diagnostics": metric_diagnostics,
        "astra_diagnostics": expert_diagnostics,
        "checks": checks,
        "ok": all(checks.values()),
        "claim_boundary": (
            "Four-task local end-to-end integration and runtime smoke only. "
            "It is not a hidden-score estimate and does not authorize dev."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stage",
        choices=("prepare", "run", "audit", "all"),
        default="all",
    )
    parser.add_argument("--minutes", type=int, default=60)
    args = parser.parse_args()
    if args.stage == "prepare":
        print(json.dumps(prepare(), indent=2, sort_keys=True))
        return
    if args.stage in ("run", "all"):
        print(json.dumps(run(args.minutes), indent=2, sort_keys=True))
    if args.stage in ("audit", "all"):
        report = audit()
        OUTPUT.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
