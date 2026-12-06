"""Run the Lux half-cost A/B passes sequentially on a fixed local panel."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from src.run_arc2_candidate_notebook_panel import (
    _materialize,
    patch_for_local,
)


ROOT = Path(__file__).resolve().parents[1]


def run_pass(
    *,
    work: Path,
    pass_name: str,
    output_dir: Path,
    flags_dir: Path,
    panel: Path,
    tasks: tuple[str, ...],
    end_time: float,
    overrides: dict[str, str],
) -> dict:
    output_dir.mkdir(parents=True, exist_ok=False)
    flags_dir.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_TEST_PATH": str(panel / "challenges.json"),
            "ARC_DEBUG_KEYS": ",".join(tasks),
            "ARC_MODEL_PATH": str(
                ROOT / "models" / "qwen3_4b_grids15_sft139"
            ),
            "ARC_OUT_DIR": str(output_dir),
            "ARC_FLAG_DIR": str(flags_dir),
            "OMP_NUM_THREADS": "12",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1",
            "UNSLOTH_DISABLE_STATISTICS": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "PYTHONHASHSEED": "0",
            "ARC_N_TRAIN_AUG": "8",
            "ARC_N_EVAL_AUG": "1",
            **overrides,
        }
    )
    env.pop("KAGGLE_IS_COMPETITION_RERUN", None)
    started = time.time()
    result = subprocess.run(
        [
            sys.executable,
            str(work / "starter.py"),
            "--end-time",
            str(end_time),
            "--order",
            "cheap",
        ],
        cwd=work,
        env=env,
        check=False,
    )
    return {
        "pass": pass_name,
        "returncode": result.returncode,
        "elapsed_seconds": time.time() - started,
        "outputs": str(output_dir),
        "file_count": len(
            [path for path in output_dir.iterdir() if path.is_file()]
        ),
        "overrides": overrides,
    }


def run(
    *,
    notebook: Path,
    panel: Path,
    run_root: Path,
    minutes: int,
    tasks_override: tuple[str, ...],
    task_cap_a: int = 800,
    task_cap_b: int = 700,
    b_score_seed_offset: int = 7,
) -> dict:
    if run_root.exists():
        raise SystemExit(f"run root already exists: {run_root}")
    work = run_root / "work"
    _materialize(notebook, work)
    patch_for_local(work)
    manifest = json.loads(
        (panel / "panel_manifest.json").read_text(encoding="utf-8")
    )
    tasks = tuple(tasks_override or manifest["tasks"])
    unknown = set(tasks) - set(manifest["tasks"])
    if unknown:
        raise ValueError(f"tasks not in panel: {sorted(unknown)}")

    started = time.time()
    deadline = started + minutes * 60
    midpoint = started + 0.5 * minutes * 60
    passes = [
        {
            "pass_name": "pass_a",
            "end_time": midpoint,
            "overrides": {
                "ARC_LORA_SEED": "42",
                "ARC_TRAIN_AUG_SEED": "1",
                "ARC_EVAL_AUG_SEED": "2",
                "ARC_SCORE_SEED_OFFSET": "0",
                "ARC_TASK_CAP": str(task_cap_a),
            },
        },
        {
            "pass_name": "pass_b",
            "end_time": deadline,
            "overrides": {
                "ARC_LORA_SEED": "137",
                "ARC_TRAIN_AUG_SEED": "17",
                "ARC_EVAL_AUG_SEED": "29",
                "ARC_SCORE_SEED_OFFSET": str(b_score_seed_offset),
                "ARC_TASK_CAP": str(task_cap_b),
            },
        },
    ]
    results = []
    for item in passes:
        record = run_pass(
            work=work,
            pass_name=item["pass_name"],
            output_dir=run_root / f"treatment_outputs_{item['pass_name']}",
            flags_dir=run_root / f"flags_{item['pass_name']}",
            panel=panel,
            tasks=tasks,
            end_time=item["end_time"],
            overrides=item["overrides"],
        )
        results.append(record)
        if record["returncode"] != 0:
            break
    return {
        "returncode": 0
        if len(results) == 2
        and all(record["returncode"] == 0 for record in results)
        else 1,
        "elapsed_seconds": time.time() - started,
        "tasks": tasks,
        "passes": results,
        "work": str(work),
        "claim_boundary": (
            "One local GPU, serial A/B execution. This is not the public "
            "four-L4 runtime or a hidden-score estimate."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--notebook",
        type=Path,
        default=(
            ROOT
            / "kaggle_kernels"
            / "candidate_arc2_lux_structural"
            / "source.ipynb"
        ),
    )
    parser.add_argument("--panel-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--minutes", type=int, default=45)
    parser.add_argument("--tasks", default="")
    parser.add_argument("--task-cap-a", type=int, default=800)
    parser.add_argument("--task-cap-b", type=int, default=700)
    parser.add_argument("--b-score-seed-offset", type=int, default=7)
    args = parser.parse_args()
    report = run(
        notebook=args.notebook.resolve(),
        panel=args.panel_root.resolve(),
        run_root=args.run_root.resolve(),
        minutes=args.minutes,
        tasks_override=tuple(
            task for task in args.tasks.split(",") if task
        ),
        task_cap_a=args.task_cap_a,
        task_cap_b=args.task_cap_b,
        b_score_seed_offset=args.b_score_seed_offset,
    )
    (args.run_root.resolve() / "run_summary.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["returncode"] != 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
