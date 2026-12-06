"""Run an independent transformed stress panel for the hierarchical pixel guard."""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "arc2_woguoat_triple_pass_pixel_astra"
    / "local_work"
)
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(LOCAL_WORK) not in sys.path:
    sys.path.insert(0, str(LOCAL_WORK))

import run_arc2_transformed_support_panel as panel  # noqa: E402
import run_arc2_screen_confirm_support_panel as screen  # noqa: E402
from audit_arc2_cross_architecture_pool import (  # noqa: E402
    output_weights,
    score_outputs,
)

PANEL_ROOT = ROOT / "research" / "woguoat_pixel_stress_panel"
INPUT_DIR = PANEL_ROOT / "input"
OUTPUT = ROOT / "research" / "ARC2_WOGUOAT_PIXEL_STRESS_PANEL_20261031.json"
SOURCE_TASKS = (
    "3dc255db",
    "b5ca7ac4",
    "7ed72f31",
    "80a900e0",
)
TRANSFORM_SALT = "woguoat-pixel-confirm-v1"


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def prepare() -> dict:
    panel.PANEL_ROOT = PANEL_ROOT
    panel.INPUT_DIR = INPUT_DIR
    panel.SOURCE_TASKS = SOURCE_TASKS
    manifest = panel.prepare_panel(transform_salt=TRANSFORM_SALT)
    challenge_path = INPUT_DIR / "arc-agi_evaluation_challenges.json"
    challenges = json.loads(challenge_path.read_text(encoding="utf-8"))
    counts = {
        item["transformed_task"]: len(
            challenges[item["transformed_task"]]["train"]
        )
        for item in manifest["manifest"]
    }
    for item in manifest["manifest"]:
        item["original_train_count"] = counts[item["transformed_task"]]
    stressed, stress = screen.apply_demo_stress(
        challenges,
        manifest,
        salt=TRANSFORM_SALT,
    )
    challenge_path.write_text(json.dumps(stressed), encoding="utf-8")
    stress.update(
        {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "challenge_sha256": screen._sha256(challenge_path),
            "solution_sha256": screen._sha256(
                INPUT_DIR / "arc-agi_evaluation_solutions.json"
            ),
        }
    )
    _write_json(PANEL_ROOT / "stress_manifest.json", stress)
    return {"manifest": manifest, "stress": stress}


def run(minutes: int) -> dict:
    manifest = prepare()["manifest"]
    output_dir = PANEL_ROOT / "inference_outputs"
    flags = PANEL_ROOT / "flags"
    output_dir.mkdir(parents=True, exist_ok=True)
    flags.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_COMMIT_TASKS": ",".join(
                item["transformed_task"]
                for item in manifest["manifest"]
            ),
            "ARC_TEST_PATH": str(
                INPUT_DIR / "arc-agi_evaluation_challenges.json"
            ),
            "ARC_MODEL_PATH": str(
                ROOT / "models" / "qwen3_4b_grids15_sft139"
            ),
            "ARC_OUT_DIR": str(output_dir),
            "ARC_TELEMETRY": str(PANEL_ROOT / "telemetry.jsonl"),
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
    end_time = time.time() + minutes * 60
    command = [
        sys.executable,
        str(LOCAL_WORK / "starter.py"),
        "--end-time",
        str(end_time),
    ]
    run = subprocess.run(
        command,
        cwd=LOCAL_WORK,
        env=env,
        check=True,
    )
    return {
        "returncode": run.returncode,
        "candidate_files": len(
            [path for path in output_dir.iterdir() if path.is_file()]
        ),
        "output_dir": str(output_dir),
    }


def audit() -> dict:
    import importlib.util

    from arc_loader import ArcDataset

    spec = importlib.util.spec_from_file_location(
        "woguoat_pixel_stress_decoder",
        LOCAL_WORK / "arc_decoder.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load candidate decoder")
    decoder_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(decoder_module)
    ArcDecoder = decoder_module.ArcDecoder

    solutions = json.loads(
        (
            INPUT_DIR / "arc-agi_evaluation_solutions.json"
        ).read_text(encoding="utf-8")
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(solutions)
    task_count = len(solutions)
    data = ArcDataset.from_file(
        INPUT_DIR / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        INPUT_DIR / "arc-agi_evaluation_solutions.json"
    )
    decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    decoder.load_decoded_results(
        str(PANEL_ROOT / "inference_outputs")
    )
    control_selection = decoder.run_selection_algo()
    control_submission = data.get_submission(control_selection)
    pixel_selection = decoder.run_pixel_supermajority_overlay()
    pixel_submission = data.get_submission(pixel_selection)

    def attempts(submission):
        return {
            f"{task}_{index}": (
                np.asarray(output["attempt_1"]),
                np.asarray(output["attempt_2"]),
            )
            for task, outputs in submission.items()
            for index, output in enumerate(outputs)
        }

    control = attempts(control_submission)
    pixel = attempts(pixel_submission)
    control_score, control_solved = score_outputs(
        {key: list(value) for key, value in control.items()},
        truth,
        weights,
        task_count,
    )
    pixel_score, pixel_solved = score_outputs(
        {key: list(value) for key, value in pixel.items()},
        truth,
        weights,
        task_count,
    )
    gained = sorted(pixel_solved - control_solved)
    lost = sorted(control_solved - pixel_solved)
    oracle_outputs = sorted(
        key
        for key, samples in decoder.decoded_results.items()
        if any(
            np.array_equal(
                np.asarray(sample["solution"]),
                truth[key],
            )
            for sample in samples.values()
        )
    )
    recoverable = sorted(set(oracle_outputs) - control_solved)
    changed = sorted(
        key
        for key in control
        if not np.array_equal(control[key][1], pixel[key][1])
    )
    if not recoverable:
        decision = "inconclusive_no_recoverable_oracle"
    elif lost:
        decision = "kill_pixel_loss"
    elif gained:
        decision = "advance_pixel_mechanism"
    else:
        decision = "kill_no_replication"
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_WOGUOAT_PIXEL_STRESS_PANEL",
        "source_tasks": list(SOURCE_TASKS),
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
            "changed_outputs": changed,
        },
        "oracle": {
            "outputs": oracle_outputs,
            "recoverable": recoverable,
        },
        "decision": decision,
        "claim_boundary": (
            "Independent transformed stress panel only. No dev or hidden "
            "score claim."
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
        print(json.dumps(prepare(), indent=2, sort_keys=True))
        return
    if args.stage in ("run", "all"):
        print(json.dumps(run(args.minutes), indent=2, sort_keys=True))
    if args.stage in ("audit", "all"):
        print(json.dumps(audit(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
