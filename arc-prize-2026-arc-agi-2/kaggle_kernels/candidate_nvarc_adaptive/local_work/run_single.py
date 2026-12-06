"""Run one NVARC task serially and select an evaluation submission."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

WORK_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = WORK_DIR.parents[2]


def completed_pass_a_tasks(telemetry):
    completed = set()
    if not telemetry.is_file():
        return completed
    for line in telemetry.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (
            record.get("pass_name") == "A"
            and not record.get("timed_out", False)
        ):
            completed.add(record.get("task"))
    return completed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--task-id", default="0934a4d8")
    parser.add_argument("--all-eval", action="store_true")
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument("--max-tasks", type=int, default=None)
    parser.add_argument("--minutes", type=int, default=60)
    parser.add_argument("--inference-dir", type=Path, default=None)
    parser.add_argument("--submission", type=Path, default=None)
    args = parser.parse_args()

    model_dir = args.model_dir.expanduser().resolve()
    if not (model_dir / "config.json").is_file():
        raise SystemExit(f"model config not found: {model_dir / 'config.json'}")

    input_dir = PROJECT_ROOT / "input"
    inference_dir = args.inference_dir or (WORK_DIR / "inference_outputs")
    inference_dir = inference_dir.expanduser().resolve()
    flags_dir = WORK_DIR / "flags"
    submission = args.submission or (WORK_DIR / "submission.json")
    submission = submission.expanduser().resolve()
    for path in (inference_dir, flags_dir):
        path.mkdir(parents=True, exist_ok=True)

    challenge_path = input_dir / "arc-agi_evaluation_challenges.json"
    if args.all_eval:
        tasks = sorted(json.loads(challenge_path.read_text(encoding="utf-8")))
    else:
        tasks = [task.strip() for task in args.task_id.split(",") if task.strip()]
    if args.skip_existing:
        completed = completed_pass_a_tasks(
            WORK_DIR / "telemetry.jsonl"
        )
        tasks = [
            task
            for task in tasks
            if task not in completed
        ]
    if args.max_tasks is not None:
        tasks = tasks[: args.max_tasks]
    if not tasks:
        print("no tasks selected")
        return

    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_COMMIT_TASKS": ",".join(tasks),
            "ARC_TEST_PATH": str(challenge_path),
            "ARC_MODEL_PATH": str(model_dir),
            "ARC_OUT_DIR": str(inference_dir),
            "ARC_TELEMETRY": str(WORK_DIR / "telemetry.jsonl"),
            "ARC_FLAG_DIR": str(flags_dir),
            "ARC_BENCH": "0",
            "PYTHONUNBUFFERED": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "OMP_NUM_THREADS": "12",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1",
            "UNSLOTH_DISABLE_STATISTICS": "1",
        }
    )
    env.pop("KAGGLE_IS_COMPETITION_RERUN", None)

    end_time = time.time() + args.minutes * 60
    cmd = [sys.executable, str(WORK_DIR / "starter.py"), "--end-time", str(end_time)]
    print("tasks:", len(tasks), "first:", tasks[0], "last:", tasks[-1])
    print("running:", " ".join(cmd))
    subprocess.run(cmd, cwd=WORK_DIR, env=env, check=True)

    select_cmd = [
        sys.executable,
        str(WORK_DIR / "select_submission.py"),
        "--input-dir",
        str(input_dir),
        "--inference-dir",
        str(inference_dir),
        "--submission",
        str(submission),
    ]
    subprocess.run(select_cmd, cwd=WORK_DIR, env=env, check=True)
    print("submission:", submission)


if __name__ == "__main__":
    main()
