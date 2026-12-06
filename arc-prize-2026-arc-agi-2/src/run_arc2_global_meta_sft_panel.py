"""Run and audit the global meta-SFT adapter on a fixed ARC2 panel."""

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
    / "candidate_nvarc_adaptive"
    / "local_work"
)
CONTROL_OUTPUTS = CANDIDATE_WORK / "full_eval_passA"
ADAPTER = ROOT / "models" / "arc2_global_meta_sft_rank256"
ROOT_OUT = ROOT / "research" / "arc2_global_meta_sft_panel"
WORK = ROOT_OUT / "work"
OUTPUT = ROOT / "research" / "ARC2_GLOBAL_META_SFT_PANEL_20261031.json"
TASKS = (
    "2b83f449",
    "8e5c0c38",
    "31f7f899",
    "0934a4d8",
    "28a6681f",
    "dd6b8c4b",
    "135a2760",
    "1ae2feb7",
)


def prepare() -> dict:
    WORK.mkdir(parents=True, exist_ok=True)
    for source in CANDIDATE_WORK.glob("*.py"):
        shutil.copy2(source, WORK / source.name)
    solver = WORK / "arc_solver.py"
    text = solver.read_text(encoding="utf-8")
    marker = (
        "    default_weights = get_peft_model_state_dict("
        "model, adapter_name=\"default\")"
    )
    if text.count(marker) != 1:
        raise RuntimeError("default_weights marker must occur once")
    injection = '''    global_adapter_path = os.getenv("ARC_GLOBAL_ADAPTER", "")
    if global_adapter_path:
        from safetensors.torch import load_file
        adapter_file = os.path.join(
            global_adapter_path,
            "adapter_model.safetensors",
        )
        global_state = load_file(adapter_file)
        set_peft_model_state_dict(
            model,
            global_state,
            adapter_name="default",
        )
        print(
            f"[Rank {rank}] loaded global adapter tensors: "
            f"{len(global_state)}"
        )

'''
    text = text.replace(marker, injection + marker, 1)
    solver.write_text(text, encoding="utf-8")
    compile(text, str(solver), "exec")
    return {
        "work": str(WORK),
        "tasks": list(TASKS),
        "adapter": str(ADAPTER),
    }


def run(minutes: int) -> dict:
    prepare()
    output_dir = ROOT_OUT / "inference_outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise RuntimeError("global meta-SFT output directory is not empty")
    flags = ROOT_OUT / "flags"
    flags.mkdir(parents=True, exist_ok=True)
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
            "ARC_GLOBAL_ADAPTER": str(ADAPTER),
            "ARC_OUT_DIR": str(output_dir),
            "ARC_TELEMETRY": str(ROOT_OUT / "telemetry.jsonl"),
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


def _decoder_module():
    spec = importlib.util.spec_from_file_location(
        "global_meta_sft_decoder",
        WORK / "arc_decoder.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load decoder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _score(
    submission: dict,
    truth: dict,
    weights: dict,
    task_count: int,
):
    from audit_arc2_cross_architecture_pool import (
        attempts_from_submission,
        score_outputs,
    )

    return score_outputs(
        {
            key: list(value)
            for key, value in attempts_from_submission(submission).items()
        },
        truth,
        weights,
        task_count,
    )


def audit() -> dict:
    sys.path.insert(0, str(CANDIDATE_WORK))
    sys.path.insert(0, str(ROOT / "src"))
    from arc_loader import ArcDataset
    from audit_arc2_cross_architecture_pool import output_weights

    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    panel_solutions = {task: solutions[task] for task in TASKS}
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task in TASKS
        for index, grid in enumerate(solutions[task])
    }
    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    data = data.change_keys(list(TASKS), keep_flags=True)
    module = _decoder_module()
    control_decoder = module.ArcDecoder(
        data.split_multi_replies(),
        2,
    )
    control_decoder.load_decoded_results(str(CONTROL_OUTPUTS))
    panel_keys = set(data.split_multi_replies().keys)
    control_decoder.decoded_results = {
        key: samples
        for key, samples in control_decoder.decoded_results.items()
        if key in panel_keys
    }
    control_selection = control_decoder.run_selection_algo()
    control = data.get_submission(control_selection)

    treatment_decoder = module.ArcDecoder(
        data.split_multi_replies(),
        2,
    )
    treatment_decoder.load_decoded_results(
        str(ROOT_OUT / "inference_outputs")
    )
    treatment_decoder.decoded_results = {
        key: samples
        for key, samples in treatment_decoder.decoded_results.items()
        if key in panel_keys
    }
    treatment_selection = treatment_decoder.run_selection_algo()
    treatment = data.get_submission(treatment_selection)
    for task in TASKS:
        for index, output in enumerate(treatment[task]):
            key = f"{task}_{index}"
            attempt1 = np.asarray(control[task][index]["attempt_1"])
            attempt2 = np.asarray(control[task][index]["attempt_2"])
            choice = next(
                (
                    np.asarray(candidate)
                    for candidate in treatment_selection.get(key, [])
                    if not np.array_equal(
                        np.asarray(candidate),
                        attempt1,
                    )
                    and np.asarray(candidate).shape in {
                        attempt1.shape,
                        attempt2.shape,
                    }
                ),
                attempt2,
            )
            output["attempt_1"] = control[task][index]["attempt_1"]
            output["attempt_2"] = choice.tolist()

    weights = output_weights(panel_solutions)
    control_score, control_solved = _score(
        control,
        truth,
        weights,
        len(panel_solutions),
    )
    treatment_score, treatment_solved = _score(
        treatment,
        truth,
        weights,
        len(panel_solutions),
    )
    gained = sorted(treatment_solved - control_solved)
    lost = sorted(control_solved - treatment_solved)
    oracle_diagnostics = {}
    for key, target in truth.items():
        control_pool = control_decoder.decoded_results.get(key, {})
        treatment_pool = treatment_decoder.decoded_results.get(key, {})
        control_oracle = any(
            np.array_equal(np.asarray(sample["solution"]), target)
            for sample in control_pool.values()
        )
        treatment_oracle = any(
            np.array_equal(np.asarray(sample["solution"]), target)
            for sample in treatment_pool.values()
        )
        oracle_diagnostics[key] = {
            "control": control_oracle,
            "meta_sft": treatment_oracle,
            "newly_covered": treatment_oracle and not control_oracle,
            "lost": control_oracle and not treatment_oracle,
        }
    telemetry_path = ROOT_OUT / "telemetry.jsonl"
    telemetry = []
    if telemetry_path.is_file():
        telemetry = [
            json.loads(line)
            for line in telemetry_path.read_text(
                encoding="utf-8"
            ).splitlines()
            if line.strip()
        ]
    timed_out_tasks = sorted(
        {
            row["task"]
            for row in telemetry
            if row.get("timed_out")
        }
    )
    checks = {
        "all_tasks_present": set(treatment) == set(TASKS),
        "no_budget_timeouts": not timed_out_tasks,
        "zero_output_losses": not lost,
        "net_new_output": bool(gained),
        "attempt1_unchanged": all(
            np.array_equal(
                np.asarray(control[task][index]["attempt_1"]),
                np.asarray(treatment[task][index]["attempt_1"]),
            )
            for task in TASKS
            for index in range(len(control[task]))
        ),
    }
    return {
        "schema_version": 1,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_GLOBAL_META_SFT_PANEL",
        "tasks": list(TASKS),
        "adapter": str(ADAPTER),
        "control": {
            "score": control_score,
            "task_units": control_score * len(TASKS) / 100.0,
            "solved": sorted(control_solved),
        },
        "meta_sft": {
            "score": treatment_score,
            "task_units": treatment_score * len(TASKS) / 100.0,
            "delta_points": treatment_score - control_score,
            "gained": gained,
            "lost": lost,
            "oracle_diagnostics": oracle_diagnostics,
            "newly_covered_outputs": sorted(
                key
                for key, row in oracle_diagnostics.items()
                if row["newly_covered"]
            ),
            "lost_oracle_outputs": sorted(
                key
                for key, row in oracle_diagnostics.items()
                if row["lost"]
            ),
        },
        "timed_out_tasks": timed_out_tasks,
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "advance_global_meta_sft"
            if all(checks.values())
            else "reject_global_meta_sft"
        ),
        "claim_boundary": (
            "Eight-task task-disjoint local TTT panel. It validates whether "
            "the global adapter improves generation, not hidden score."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stage",
        choices=("prepare", "run", "audit", "all"),
        default="all",
    )
    parser.add_argument("--minutes", type=int, default=90)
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
