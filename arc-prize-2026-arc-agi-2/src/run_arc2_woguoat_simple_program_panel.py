"""Run and audit a local four-task holdout for simple ARC programs."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_WORK = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_pixel_astra"
    / "local_work"
)
ROOT_OUT = ROOT / "research" / "woguoat_simple_program_test_panel"
WORK = ROOT_OUT / "work"
OUTPUT = ROOT / "research" / "ARC2_SIMPLE_PROGRAM_TEST_PANEL_20261031.json"
DEFAULT_TASKS = (
    "0d3d703e",
    "1cf80156",
    "1f85a75f",
    "3c9b0459",
)
TASKS = DEFAULT_TASKS


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def prepare() -> dict:
    WORK.mkdir(parents=True, exist_ok=True)
    for source in CANDIDATE_WORK.glob("*.py"):
        shutil.copy2(source, WORK / source.name)
    return {
        "work": str(WORK),
        "tasks": list(TASKS),
        "test_path": str(
            ROOT / "input" / "arc-agi_test_challenges.json"
        ),
    }


def run(minutes: int) -> dict:
    prepare()
    output_dir = ROOT_OUT / "inference_outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise RuntimeError("simple-program panel output is not empty")
    flags = ROOT_OUT / "flags"
    flags.mkdir(parents=True, exist_ok=True)
    telemetry = ROOT_OUT / "telemetry.jsonl"
    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_COMMIT_TASKS": ",".join(TASKS),
            "ARC_TEST_PATH": str(
                ROOT / "input" / "arc-agi_test_challenges.json"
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
            str(WORK / "starter.py"),
            "--end-time",
            str(time.time() + minutes * 60),
        ],
        cwd=WORK,
        env=env,
        check=True,
    )
    return {
        "returncode": result.returncode,
        "candidate_files": len(
            [path for path in output_dir.iterdir() if path.is_file()]
        ),
    }


def _load_decoder():
    spec = importlib.util.spec_from_file_location(
        "simple_program_decoder",
        CANDIDATE_WORK / "arc_decoder.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load candidate decoder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def audit() -> dict:
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(CANDIDATE_WORK))
    from arc_loader import ArcDataset
    from audit_arc2_cross_architecture_pool import (
        attempts_from_submission,
        output_weights,
        score_outputs,
    )
    from src.arc2_simple_program_expert import predict_candidates

    challenges = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_training_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task in TASKS
        for index, grid in enumerate(solutions[task])
    }
    weights = output_weights(
        {task: solutions[task] for task in TASKS}
    )
    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_test_challenges.json"
    ).load_replies(
        ROOT / "input" / "arc-agi_training_solutions.json"
    )
    data = data.change_keys(list(TASKS), keep_flags=True)
    module = _load_decoder()
    decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(
        str(ROOT_OUT / "inference_outputs")
    )
    control_selection = decoder.run_selection_algo()
    control = data.get_submission(control_selection)
    treatment = json.loads(json.dumps(control))
    expert = {}
    changed = []
    for task in TASKS:
        predictions = predict_candidates(challenges[task])
        expert[task] = predictions
        for index, prediction in enumerate(predictions):
            value = np.asarray(prediction)
            key = f"{task}:{index}"
            if np.array_equal(
                value,
                np.asarray(treatment[task][index]["attempt_2"]),
            ):
                continue
            treatment[task][index]["attempt_2"] = value.tolist()
            changed.append(key)
    control_attempts = attempts_from_submission(control)
    treatment_attempts = attempts_from_submission(treatment)
    control_score, control_solved = score_outputs(
        {key: list(value) for key, value in control_attempts.items()},
        truth,
        weights,
        len(TASKS),
    )
    treatment_score, treatment_solved = score_outputs(
        {key: list(value) for key, value in treatment_attempts.items()},
        truth,
        weights,
        len(TASKS),
    )
    gained = sorted(treatment_solved - control_solved)
    lost = sorted(control_solved - treatment_solved)
    expert_exact = {
        task: all(
            np.array_equal(
                np.asarray(prediction),
                np.asarray(solutions[task][index]),
            )
            for index, prediction in enumerate(predictions)
        )
        for task, predictions in expert.items()
    }
    checks = {
        "all_tasks_present": set(control) == set(TASKS),
        "expert_predictions_exact": all(expert_exact.values()),
        "attempt1_unchanged": all(
            np.array_equal(
                np.asarray(control[task][index]["attempt_1"]),
                np.asarray(treatment[task][index]["attempt_1"]),
            )
            for task in TASKS
            for index in range(len(control[task]))
        ),
        "zero_output_losses": not lost,
        "net_new_output": len(gained) >= 1,
    }
    return {
        "schema_version": 1,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_SIMPLE_PROGRAM_TEST_PANEL",
        "tasks": list(TASKS),
        "candidate_files": len(
            [
                path
                for path in (ROOT_OUT / "inference_outputs").iterdir()
                if path.is_file()
            ]
        ),
        "control": {
            "score": control_score,
            "task_units": control_score * len(TASKS) / 100.0,
            "solved": sorted(control_solved),
        },
        "simple_program": {
            "score": treatment_score,
            "task_units": treatment_score * len(TASKS) / 100.0,
            "delta_points": treatment_score - control_score,
            "gained": gained,
            "lost": lost,
            "changed_outputs": changed,
            "expert_exact": expert_exact,
        },
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "advance_simple_program_hybrid"
            if all(checks.values())
            else "reject_simple_program_hybrid"
        ),
        "claim_boundary": (
            f"{len(TASKS)}-task local TTT panel selected from "
            "demonstration-complete "
            "test-split coverage. It is not a hidden-score estimate and does "
            "not authorize dev."
        ),
    }


def main() -> None:
    global ROOT_OUT, WORK, OUTPUT, TASKS
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stage",
        choices=("prepare", "run", "audit", "all"),
        default="all",
    )
    parser.add_argument("--minutes", type=int, default=45)
    parser.add_argument(
        "--tasks",
        default=",".join(DEFAULT_TASKS),
    )
    parser.add_argument(
        "--output-name",
        default="woguoat_simple_program_test_panel",
    )
    parser.add_argument(
        "--result-name",
        default="ARC2_SIMPLE_PROGRAM_TEST_PANEL_20261031.json",
    )
    args = parser.parse_args()
    TASKS = tuple(
        task.strip() for task in args.tasks.split(",") if task.strip()
    )
    if not TASKS:
        raise SystemExit("no tasks selected")
    ROOT_OUT = ROOT / "research" / args.output_name
    WORK = ROOT_OUT / "work"
    OUTPUT = ROOT / "research" / args.result_name
    if args.stage == "prepare":
        print(json.dumps(prepare(), indent=2, sort_keys=True))
        return
    if args.stage in ("run", "all"):
        print(json.dumps(run(args.minutes), indent=2, sort_keys=True))
    if args.stage in ("audit", "all"):
        report = audit()
        _write_json(OUTPUT, report)
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
