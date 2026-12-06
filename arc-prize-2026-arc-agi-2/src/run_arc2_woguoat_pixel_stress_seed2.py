"""Second-seed robustness replay for the hierarchical pixel selector."""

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
PANEL_ROOT = ROOT / "research" / "woguoat_pixel_stress_panel"
SEED2_ROOT = ROOT / "research" / "woguoat_pixel_stress_seed2"
WORK = SEED2_ROOT / "work"
OUTPUT = ROOT / "research" / "ARC2_WOGUOAT_PIXEL_STRESS_SEED2_20261031.json"

if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from audit_arc2_cross_architecture_pool import (  # noqa: E402
    output_weights,
    score_outputs,
)


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def prepare_work() -> dict:
    WORK.mkdir(parents=True, exist_ok=True)
    copied = []
    for source in sorted(CANDIDATE_WORK.glob("*.py")):
        target = WORK / source.name
        shutil.copy2(source, target)
        copied.append(source.name)
    scheduler = WORK / "arc_sched.py"
    text = scheduler.read_text(encoding="utf-8")
    start = text.index("PASS_SEEDS = {")
    end = text.index("\n}\n", start) + 3
    replacement = (
        "PASS_SEEDS = {\n"
        '    "A": dict(train_seed=101, lora_seed=1042, eval_seed=1002, '
        'suffix=""),\n'
        '    "B": dict(train_seed=211, lora_seed=2042, eval_seed=2002, '
        'suffix=".p2"),\n'
        "}\n"
    )
    scheduler.write_text(
        text[:start] + replacement + text[end:],
        encoding="utf-8",
    )
    compile(scheduler.read_text(encoding="utf-8"), str(scheduler), "exec")
    return {"copied": copied, "scheduler": str(scheduler)}


def run(minutes: int) -> dict:
    prepared = prepare_work()
    output_dir = SEED2_ROOT / "inference_outputs"
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError("seed-2 output directory is not empty")
    output_dir.mkdir(parents=True, exist_ok=True)
    flags = SEED2_ROOT / "flags"
    flags.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(
        (PANEL_ROOT / "manifest.json").read_text(encoding="utf-8")
    )
    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_COMMIT_TASKS": ",".join(
                item["transformed_task"]
                for item in manifest["manifest"]
            ),
            "ARC_TEST_PATH": str(
                PANEL_ROOT
                / "input"
                / "arc-agi_evaluation_challenges.json"
            ),
            "ARC_MODEL_PATH": str(
                ROOT / "models" / "qwen3_4b_grids15_sft139"
            ),
            "ARC_OUT_DIR": str(output_dir),
            "ARC_TELEMETRY": str(SEED2_ROOT / "telemetry.jsonl"),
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
        **prepared,
        "returncode": result.returncode,
        "candidate_files": len(
            [path for path in output_dir.iterdir() if path.is_file()]
        ),
    }


def _load_decoder():
    spec = importlib.util.spec_from_file_location(
        "seed2_pixel_decoder",
        CANDIDATE_WORK / "arc_decoder.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load candidate decoder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def audit() -> dict:
    sys.path.insert(0, str(CANDIDATE_WORK))
    from arc_loader import ArcDataset

    input_dir = PANEL_ROOT / "input"
    solutions = json.loads(
        (input_dir / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)
    task_count = len(solutions)
    data = ArcDataset.from_file(
        input_dir / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        input_dir / "arc-agi_evaluation_solutions.json"
    )
    module = _load_decoder()
    decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(SEED2_ROOT / "inference_outputs"))
    control_selection = decoder.run_selection_algo()
    control = data.get_submission(control_selection)
    pixel_selection = decoder.run_pixel_supermajority_overlay()
    pixel = data.get_submission(pixel_selection)

    def attempts(submission):
        return {
            f"{task}_{index}": (
                np.asarray(output["attempt_1"]),
                np.asarray(output["attempt_2"]),
            )
            for task, outputs in submission.items()
            for index, output in enumerate(outputs)
        }

    control_attempts = attempts(control)
    pixel_attempts = attempts(pixel)
    control_score, control_solved = score_outputs(
        {key: list(value) for key, value in control_attempts.items()},
        truth,
        weights,
        task_count,
    )
    pixel_score, pixel_solved = score_outputs(
        {key: list(value) for key, value in pixel_attempts.items()},
        truth,
        weights,
        task_count,
    )
    oracle = sorted(
        key
        for key, samples in decoder.decoded_results.items()
        if any(
            np.array_equal(np.asarray(sample["solution"]), truth[key])
            for sample in samples.values()
        )
    )
    recoverable = sorted(set(oracle) - control_solved)
    gained = sorted(pixel_solved - control_solved)
    lost = sorted(control_solved - pixel_solved)
    if not recoverable:
        decision = "inconclusive_no_recoverable_oracle"
    elif lost:
        decision = "kill_seed2_loss"
    elif gained:
        decision = "advance_seed2_stable"
    else:
        decision = "kill_seed2_no_replication"
    report = {
        "schema_version": 1,
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_WOGUOAT_PIXEL_STRESS_SEED2",
        "seeds": {
            "A": {"train": 101, "lora": 1042, "eval": 1002},
            "B": {"train": 211, "lora": 2042, "eval": 2002},
        },
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
        },
        "pixel": {
            "score": pixel_score,
            "delta_points": pixel_score - control_score,
            "solved": sorted(pixel_solved),
            "gained": gained,
            "lost": lost,
        },
        "oracle": {"outputs": oracle, "recoverable": recoverable},
        "decision": decision,
        "claim_boundary": (
            "Second-seed local stress evidence only. No dev or hidden-score "
            "claim."
        ),
    }
    _write_json(OUTPUT, report)
    return report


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
        print(json.dumps(prepare_work(), indent=2, sort_keys=True))
        return
    if args.stage in ("run", "all"):
        print(json.dumps(run(args.minutes), indent=2, sort_keys=True))
    if args.stage in ("audit", "all"):
        print(json.dumps(audit(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
