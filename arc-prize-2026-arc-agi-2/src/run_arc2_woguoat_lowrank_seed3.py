"""Third-seed diagnostic for the failed low-rank b5ca stress candidate."""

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
PANEL = ROOT / "research" / "woguoat_pixel_stress_panel"
TASK = "tx17fafab979"
ROOT_OUT = ROOT / "research" / "woguoat_lowrank_seed3"
WORK = ROOT_OUT / "work"
OUTPUT = ROOT / "research" / "ARC2_WOGUOAT_LOWRANK_SEED3_20261031.json"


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
    scheduler = WORK / "arc_sched.py"
    text = scheduler.read_text(encoding="utf-8")
    start = text.index("PASS_SEEDS = {")
    end = text.index("\n}\n", start) + 3
    replacement = (
        "PASS_SEEDS = {\n"
        '    "A": dict(train_seed=307, lora_seed=3042, eval_seed=3002, '
        'suffix=""),\n'
        '    "B": dict(train_seed=401, lora_seed=4042, eval_seed=4002, '
        'suffix=".p2"),\n'
        "}\n"
    )
    scheduler.write_text(text[:start] + replacement + text[end:], encoding="utf-8")
    compile(scheduler.read_text(encoding="utf-8"), str(scheduler), "exec")
    return {"work": str(WORK), "task": TASK}


def run(minutes: int) -> dict:
    prepare()
    output_dir = ROOT_OUT / "inference_outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise RuntimeError("seed-3 output directory is not empty")
    flags = ROOT_OUT / "flags"
    flags.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_COMMIT_TASKS": TASK,
            "ARC_TEST_PATH": str(PANEL / "input" / "arc-agi_evaluation_challenges.json"),
            "ARC_MODEL_PATH": str(ROOT / "models" / "qwen3_4b_grids15_sft139"),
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


def _load_decoder():
    spec = importlib.util.spec_from_file_location(
        "seed3_decoder",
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

    solutions = json.loads(
        (PANEL / "input" / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    truth = np.asarray(solutions[TASK][0])
    data = ArcDataset.from_file(
        PANEL / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        PANEL / "input" / "arc-agi_evaluation_solutions.json"
    )
    module = _load_decoder()
    decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(ROOT_OUT / "inference_outputs"))
    primary, secondary = decoder.split_passes(decoder.decoded_results)
    key = f"{TASK}_0"
    rows = {}
    for name, pool in (("A", primary), ("B", secondary)):
        ranked = module.ranked_kgmon(pool.get(key, {}))
        rows[name] = {
            "candidate_count": len(ranked),
            "truth_ranks": [
                rank
                for rank, (_, grid) in enumerate(ranked, start=1)
                if np.array_equal(np.asarray(grid), truth)
            ],
            "top": [
                {
                    "kgmon": float(score),
                    "truth": bool(np.array_equal(np.asarray(grid), truth)),
                }
                for score, grid in ranked[:6]
            ],
        }
    control_selection = decoder.run_selection_algo()
    control = data.get_submission(
        {k: v for k, v in control_selection.items() if k == key}
    )
    control_solved = any(
        np.array_equal(np.asarray(control[TASK][0][name]), truth)
        for name in ("attempt_1", "attempt_2")
    )
    top2 = {
        name: any(rank <= 2 for rank in rows[name]["truth_ranks"])
        for name in rows
    }
    if control_solved or any(top2.values()):
        decision = "advance_lowrank_carrier"
    elif rows["A"]["truth_ranks"] or rows["B"]["truth_ranks"]:
        decision = "inconclusive_truth_below_top2"
    else:
        decision = "inconclusive_truth_absent"
    report = {
        "schema_version": 1,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_WOGUOAT_LOWRANK_SEED3",
        "task": TASK,
        "control_solved": bool(control_solved),
        "top2_contains_truth": top2,
        "rows": rows,
        "decision": decision,
        "claim_boundary": "Single-task third-seed diagnostic; no dev or hidden-score claim.",
    }
    _write_json(OUTPUT, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=("prepare", "run", "audit", "all"), default="all")
    parser.add_argument("--minutes", type=int, default=45)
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
