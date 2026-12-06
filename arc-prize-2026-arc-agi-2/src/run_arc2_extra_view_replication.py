"""Second-seed replication of confidence-gated extra views on one ARC2 task."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
from collections import Counter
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
ROOT_OUT = ROOT / "research" / "woguoat_extra_view_seed2_replication"
WORK = ROOT_OUT / "work"
OUTPUT = (
    ROOT
    / "research"
    / "ARC2_EXTRA_VIEW_SEED2_REPLICATION_20261031.json"
)
TASK = "8e5c0c38"


def prepare() -> dict:
    WORK.mkdir(parents=True, exist_ok=True)
    for source in CANDIDATE_WORK.glob("*.py"):
        shutil.copy2(source, WORK / source.name)
    scheduler = WORK / "arc_sched.py"
    text = scheduler.read_text(encoding="utf-8")
    text = text.replace(
        "LEVEL1_RHO = float(\"inf\")",
        "LEVEL1_RHO = 0.0",
        1,
    )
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
    scheduler.write_text(
        text[:start] + replacement + text[end:],
        encoding="utf-8",
    )
    compile(scheduler.read_text(encoding="utf-8"), str(scheduler), "exec")
    return {
        "work": str(WORK),
        "task": TASK,
        "forced_extra_views": False,
        "LEVEL1_RHO": 0.0,
    }


def run(minutes: int) -> dict:
    prepare()
    output_dir = ROOT_OUT / "inference_outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise RuntimeError("replication output is not empty")
    flags = ROOT_OUT / "flags"
    flags.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_COMMIT_TASKS": TASK,
            "ARC_TEST_PATH": str(
                ROOT / "input" / "arc-agi_evaluation_challenges.json"
            ),
            "ARC_MODEL_PATH": str(
                ROOT / "models" / "qwen3_4b_grids15_sft139"
            ),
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
        "extra_view_replication_decoder",
        WORK / "arc_decoder.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load decoder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def audit() -> dict:
    sys.path.insert(0, str(CANDIDATE_WORK))
    from arc_loader import ArcDataset
    from audit_arc2_cross_architecture_pool import (
        output_weights,
        score_outputs,
    )

    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    truth = {
        f"{TASK}_{index}": np.asarray(grid)
        for index, grid in enumerate(solutions[TASK])
    }
    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    data = data.change_keys([TASK], keep_flags=True)
    module = _decoder_module()
    decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(
        str(ROOT_OUT / "inference_outputs")
    )
    full_results = decoder.decoded_results
    base_results = {
        key: {
            sample_id: sample
            for sample_id, sample in samples.items()
            if ".x" not in sample_id.split(".out", 1)[0]
        }
        for key, samples in full_results.items()
    }
    base_decoder = module.ArcDecoder(
        data.split_multi_replies(),
        2,
    )
    base_decoder.decoded_results = base_results
    control_selection = base_decoder.run_selection_algo()
    control = data.get_submission(control_selection)
    treatment_selection = decoder.run_selection_algo()
    treatment = json.loads(json.dumps(control))
    diagnostics = {}
    for key, base_guesses in control_selection.items():
        task, index_text = key.rsplit("_", 1)
        index = int(index_text)
        attempt1 = np.asarray(base_guesses[0])
        attempt2 = (
            np.asarray(base_guesses[1])
            if len(base_guesses) > 1
            else attempt1.copy()
        )
        choice = next(
            (
                np.asarray(candidate)
                for candidate in treatment_selection.get(key, [])
                if not np.array_equal(np.asarray(candidate), attempt1)
                and np.asarray(candidate).shape in {
                    attempt1.shape,
                    attempt2.shape,
                }
            ),
            attempt2,
        )
        treatment[task][index]["attempt_1"] = attempt1.tolist()
        treatment[task][index]["attempt_2"] = choice.tolist()
        base_primary = {
            sample_id: sample
            for sample_id, sample in base_results.get(key, {}).items()
            if ".p2" not in sample_id.split(".out", 1)[0]
        }
        support = Counter(
            module.hashable(sample["solution"])
            for sample in base_primary.values()
        )
        diagnostics[key] = {
            "base_c1": max(support.values(), default=0),
            "base_c2": sorted(support.values(), reverse=True)[1]
            if len(support) > 1
            else 0,
            "control_attempt1": base_guesses[0].tolist(),
            "control_attempt2": attempt2.tolist(),
            "treatment_attempt2": choice.tolist(),
            "truth_rank_base": [
                rank
                for rank, (_, grid) in enumerate(
                    module.ranked_kgmon(base_results.get(key, {})),
                    1,
                )
                if np.array_equal(np.asarray(grid), truth[key])
            ],
            "truth_rank_full": [
                rank
                for rank, (_, grid) in enumerate(
                    module.ranked_kgmon(full_results.get(key, {})),
                    1,
                )
                if np.array_equal(np.asarray(grid), truth[key])
            ],
        }
    weights = output_weights({TASK: solutions[TASK]})
    control_score, control_solved = score_outputs(
        {
            key: [
                np.asarray(control[TASK][index]["attempt_1"]),
                np.asarray(control[TASK][index]["attempt_2"]),
            ]
            for index, key in enumerate(truth)
        },
        truth,
        weights,
        1,
    )
    treatment_score, treatment_solved = score_outputs(
        {
            key: [
                np.asarray(treatment[TASK][index]["attempt_1"]),
                np.asarray(treatment[TASK][index]["attempt_2"]),
            ]
            for index, key in enumerate(truth)
        },
        truth,
        weights,
        1,
    )
    timed_out = False
    telemetry_path = ROOT_OUT / "telemetry.jsonl"
    if telemetry_path.is_file():
        timed_out = any(
            row.get("timed_out")
            for row in (
                json.loads(line)
                for line in telemetry_path.read_text(
                    encoding="utf-8"
                ).splitlines()
                if line.strip()
            )
        )
    gained = sorted(treatment_solved - control_solved)
    lost = sorted(control_solved - treatment_solved)
    extra_files = [
        path
        for path in (ROOT_OUT / "inference_outputs").iterdir()
        if ".x" in path.name
    ]
    checks = {
        "extra_views_triggered": bool(extra_files),
        "no_timeout": not timed_out,
        "zero_output_losses": not lost,
        "net_new_output": bool(gained),
        "attempt1_unchanged": all(
            np.array_equal(
                np.asarray(control[TASK][index]["attempt_1"]),
                np.asarray(treatment[TASK][index]["attempt_1"]),
            )
            for index in range(len(truth))
        ),
    }
    return {
        "schema_version": 1,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_EXTRA_VIEW_SEED2_REPLICATION",
        "task": TASK,
        "candidate_files": len(
            [
                path
                for path in (ROOT_OUT / "inference_outputs").iterdir()
                if path.is_file()
            ]
        ),
        "extra_view_files": len(extra_files),
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
        },
        "extra_views": {
            "score": treatment_score,
            "delta_points": treatment_score - control_score,
            "gained": gained,
            "lost": lost,
        },
        "diagnostics": diagnostics,
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "replicated_extra_view_gain"
            if all(checks.values())
            else "reject_extra_view_replication"
        ),
        "claim_boundary": (
            "Single-task second-seed local replication. It validates candidate "
            "generation only. No dev authorization."
        ),
    }


def main() -> None:
    global ROOT_OUT, WORK, OUTPUT
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stage",
        choices=("prepare", "run", "audit", "all"),
        default="all",
    )
    parser.add_argument("--minutes", type=int, default=30)
    parser.add_argument(
        "--output-name",
        default="woguoat_extra_view_seed2_replication",
    )
    parser.add_argument(
        "--result-name",
        default="ARC2_EXTRA_VIEW_SEED2_REPLICATION_20261031.json",
    )
    args = parser.parse_args()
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
        OUTPUT.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
