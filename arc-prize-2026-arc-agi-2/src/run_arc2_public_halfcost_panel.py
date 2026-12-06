"""Run a local ARC2 public half-cost NVARC pass on a fixed panel."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_WORK = Path(
    "/root/arc2_artifacts/public_kernel_sushanth/work_public"
)
MODEL = ROOT / "models" / "qwen3_4b_grids15_sft139"
PASS_SEEDS = {
    "A": {
        "ARC_LORA_SEED": "42",
        "ARC_TRAIN_AUG_SEED": "1",
        "ARC_EVAL_AUG_SEED": "2",
    },
    "B": {
        "ARC_LORA_SEED": "137",
        "ARC_TRAIN_AUG_SEED": "17",
        "ARC_EVAL_AUG_SEED": "29",
    },
    "C": {
        "ARC_LORA_SEED": "911",
        "ARC_TRAIN_AUG_SEED": "53",
        "ARC_EVAL_AUG_SEED": "71",
        "ARC_SCORE_SEED_OFFSET": "23",
    },
}


def prepare(panel_root: Path, run_root: Path) -> dict:
    manifest = json.loads(
        (panel_root / "panel_manifest.json").read_text(encoding="utf-8")
    )
    work = run_root / "work"
    if work.exists() and any(work.iterdir()):
        raise RuntimeError(f"work directory is non-empty: {work}")
    work.mkdir(parents=True, exist_ok=True)
    for source in PUBLIC_WORK.glob("*.py"):
        shutil.copy2(source, work / source.name)
    keys = run_root / "keys.json"
    keys.write_text(
        json.dumps(list(manifest["tasks"]), indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "work": str(work),
        "keys": str(keys),
        "tasks": len(manifest["tasks"]),
    }


def run_pass(
    *,
    panel_root: Path,
    run_root: Path,
    pass_name: str,
    minutes: int,
) -> dict:
    if pass_name not in PASS_SEEDS:
        raise ValueError(f"unknown pass: {pass_name}")
    work = run_root / "work"
    if not (work / "starter.py").is_file():
        prepare(panel_root, run_root)
    keys = run_root / "keys.json"
    output_dir = run_root / f"{pass_name}_outputs"
    flags_dir = run_root / f"{pass_name}_flags"
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(f"output directory is non-empty: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    flags_dir.mkdir(parents=True, exist_ok=True)
    telemetry = run_root / f"{pass_name}_telemetry.jsonl"
    env = dict(os.environ)
    is_reseed = pass_name == "C"
    task_config = panel_root / "task_config.json"
    env.update(
        {
            "ARC_N_TRAIN_AUG": "8",
            "ARC_N_EVAL_AUG": "2" if is_reseed else "1",
            "ARC_TASK_CAP": "950" if is_reseed else "800",
            "ARC_DFS_WINDOW": "540",
            "ARC_MIN_PROB": "0.15" if is_reseed else "0.2",
            "ARC_MODEL_PATH": str(MODEL),
            "ARC_OUT_DIR": str(output_dir),
            "ARC_TELEMETRY_FILE": str(telemetry),
            "ARC_PASS_NAME": pass_name,
            "ARC_FLAG_DIR": str(flags_dir),
            "ARC_BENCH": "0",
            "ARC_MERGE_LORA": "0",
            "ARC_N_WORKERS": "1",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1",
            "UNSLOTH_DISABLE_STATISTICS": "1",
            "OMP_NUM_THREADS": "12",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            **PASS_SEEDS[pass_name],
        }
    )
    if is_reseed:
        if not task_config.is_file():
            raise FileNotFoundError(task_config)
        env["ARC_TASK_CONFIG_FILE"] = str(task_config)
    env.pop("KAGGLE_IS_COMPETITION_RERUN", None)
    started = time.time()
    result = subprocess.run(
        [
            sys.executable,
            str(work / "starter.py"),
            "--end-time",
            str(started + minutes * 60),
            "--keys-file",
            str(keys),
            "--nprocs",
            "1",
            "--order",
            "file",
            "--test-path",
            str(panel_root / "challenges.json"),
            "--marker-dir",
            str(flags_dir),
        ],
        cwd=work,
        env=env,
        check=False,
    )
    return {
        "pass": pass_name,
        "returncode": result.returncode,
        "elapsed_seconds": time.time() - started,
        "candidate_files": sum(
            path.is_file() for path in output_dir.rglob("*")
        ),
        "output_dir": str(output_dir),
        "telemetry": str(telemetry),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--pass-name", choices=("A", "B", "C"), required=True)
    parser.add_argument("--minutes", type=int, default=90)
    args = parser.parse_args()
    panel_root = args.panel_root.resolve()
    run_root = args.run_root.resolve()
    if not (run_root / "work" / "starter.py").is_file():
        print(
            json.dumps(
                prepare(panel_root, run_root),
                indent=2,
                sort_keys=True,
            )
        )
    print(
        json.dumps(
            run_pass(
                panel_root=panel_root,
                run_root=run_root,
                pass_name=args.pass_name,
                minutes=args.minutes,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
