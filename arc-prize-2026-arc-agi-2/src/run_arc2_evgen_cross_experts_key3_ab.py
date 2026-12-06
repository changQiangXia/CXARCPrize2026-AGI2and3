"""Run a serial Evgen A/B pool for the three cross-expert mechanisms.

This uses the already materialized and locally patched Evgen smoke worktree.
Only one GPU process is launched at a time.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "research" / "arc2_evgen_structural_smoke_ab2" / "work"
OUTPUT_ROOT = (
    ROOT / "research" / "arc2_evgen_cross_experts_key3_ab_20261102"
)
MODEL = ROOT / "models" / "qwen3_4b_grids15_sft139"
CHALLENGES = ROOT / "input" / "arc-agi_evaluation_challenges.json"
TASKS = ("3dc255db", "4c7dc4dd", "b5ca7ac4")
PASSES = {
    "pass_a": {
        "ARC_LORA_SEED": "42",
        "ARC_TRAIN_AUG_SEED": "1",
        "ARC_EVAL_AUG_SEED": "2",
        "ARC_SCORE_SEED_OFFSET": "0",
    },
    "pass_b": {
        "ARC_LORA_SEED": "137",
        "ARC_TRAIN_AUG_SEED": "17",
        "ARC_EVAL_AUG_SEED": "29",
        "ARC_SCORE_SEED_OFFSET": "0",
    },
}


def _environment(
    pass_name: str,
    output_dir: Path,
    flag_dir: Path,
) -> dict[str, str]:
    environment = dict(os.environ)
    environment.update(
        {
            "ARC_DEBUG_KEYS": ",".join(TASKS),
            "ARC_TEST_PATH": str(CHALLENGES),
            "ARC_MODEL_PATH": str(MODEL),
            "ARC_OUT_DIR": str(output_dir),
            "ARC_FLAG_DIR": str(flag_dir),
            "ARC_N_TRAIN_AUG": "8",
            "ARC_N_EVAL_AUG": "1",
            "ARC_TASK_CAP": "950",
            "ARC_BENCH": "0",
            "OMP_NUM_THREADS": "12",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1",
            "UNSLOTH_DISABLE_STATISTICS": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "PYTHONHASHSEED": "0",
            **PASSES[pass_name],
        }
    )
    environment.pop("KAGGLE_IS_COMPETITION_RERUN", None)
    return environment


def run() -> dict:
    if OUTPUT_ROOT.exists():
        raise RuntimeError(f"output root already exists: {OUTPUT_ROOT}")
    OUTPUT_ROOT.mkdir(parents=True)
    results = []
    for pass_name in ("pass_a", "pass_b"):
        output_dir = OUTPUT_ROOT / f"treatment_outputs_{pass_name}"
        flag_dir = OUTPUT_ROOT / f"flags_{pass_name}"
        output_dir.mkdir()
        flag_dir.mkdir()
        started = time.time()
        command = [
            sys.executable,
            str(WORK / "starter.py"),
            "--end-time",
            str(started + 45 * 60),
            "--order",
            "cheap",
        ]
        result = subprocess.run(
            command,
            cwd=WORK,
            env=_environment(pass_name, output_dir, flag_dir),
            check=False,
        )
        record = {
            "pass": pass_name,
            "returncode": result.returncode,
            "elapsed_seconds": time.time() - started,
            "file_count": len(
                [
                    path
                    for path in output_dir.iterdir()
                    if path.is_file()
                ]
            ),
            "outputs": str(output_dir),
            "overrides": PASSES[pass_name],
        }
        results.append(record)
        if result.returncode != 0:
            break
    report = {
        "schema_version": 1,
        "created_at_utc": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ",
            time.gmtime(),
        ),
        "tasks": list(TASKS),
        "passes": results,
        "returncode": (
            results[-1]["returncode"]
            if len(results) == 2
            else 1
        ),
        "work": str(WORK),
        "claim_boundary": (
            "One local RTX 4080 SUPER, serial A/B generation. This is not "
            "the four-L4 Kaggle scheduler or a hidden-score estimate."
        ),
    }
    (OUTPUT_ROOT / "run_summary.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    report = run()
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["returncode"] != 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
