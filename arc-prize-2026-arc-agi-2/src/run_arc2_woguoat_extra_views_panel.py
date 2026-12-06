"""Run and audit forced extra views on a fixed ARC2 failure panel."""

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
ROOT_OUT = ROOT / "research" / "woguoat_extra_views_failure_panel"
WORK = ROOT_OUT / "work"
OUTPUT = ROOT / "research" / "ARC2_EXTRA_VIEWS_FAILURE_PANEL_20261031.json"
TASKS = (
    "7ed72f31",
    "2b83f449",
    "8e5c0c38",
    "3e6067c3",
    "31f7f899",
    "8b7bacbf",
)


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
    text = text.replace(
        "LEVEL1_RHO = float(\"inf\")",
        "LEVEL1_RHO = 0.0",
        1,
    )
    scheduler.write_text(text, encoding="utf-8")
    solver = WORK / "arc_solver.py"
    solver_text = solver.read_text(encoding="utf-8")
    marker = (
        "todo = [bk for bk in bks if not "
        "output_confident(sols_by_bk, bk, n_views_done[bk])]"
    )
    if marker not in solver_text:
        raise RuntimeError("extra-view trigger marker not found")
    solver_text = solver_text.replace(
        marker,
        "todo = list(bks)",
        1,
    )
    solver.write_text(solver_text, encoding="utf-8")
    compile(scheduler.read_text(encoding="utf-8"), str(scheduler), "exec")
    compile(solver_text, str(solver), "exec")
    return {
        "work": str(WORK),
        "tasks": list(TASKS),
        "forced_extra_views": True,
    }


def run(minutes: int) -> dict:
    prepare()
    output_dir = ROOT_OUT / "inference_outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise RuntimeError("extra-view panel output is not empty")
    flags = ROOT_OUT / "flags"
    flags.mkdir(parents=True, exist_ok=True)
    telemetry = ROOT_OUT / "telemetry.jsonl"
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
        "extra_view_decoder",
        WORK / "arc_decoder.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load candidate decoder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def audit() -> dict:
    sys.path.insert(0, str(CANDIDATE_WORK))
    from arc_loader import ArcDataset
    from audit_arc2_cross_architecture_pool import (
        attempts_from_submission,
        output_weights,
        score_outputs,
    )

    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text(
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
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    data = data.change_keys(list(TASKS), keep_flags=True)
    module = _load_decoder()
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
    control_decoder = module.ArcDecoder(
        data.split_multi_replies(),
        2,
    )
    control_decoder.decoded_results = base_results
    control_selection = control_decoder.run_selection_algo()
    control = data.get_submission(control_selection)
    treatment_selection = decoder.run_selection_algo()
    treatment = data.get_submission(treatment_selection)
    for task in TASKS:
        for index, output in enumerate(treatment[task]):
            key = f"{task}_{index}"
            control_attempt1 = np.asarray(
                control[task][index]["attempt_1"]
            )
            control_attempt2 = np.asarray(
                control[task][index]["attempt_2"]
            )
            choice = next(
                (
                    np.asarray(candidate)
                    for candidate in treatment_selection.get(key, [])
                    if not np.array_equal(
                        np.asarray(candidate),
                        control_attempt1,
                    )
                    and np.asarray(candidate).shape
                    in {control_attempt1.shape, control_attempt2.shape}
                ),
                control_attempt2,
            )
            output["attempt_1"] = control[task][index]["attempt_1"]
            output["attempt_2"] = choice.tolist()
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
    diagnostics = {}
    primary, secondary = decoder.split_passes(full_results)
    strict_gate_threshold = 4
    eligible_tasks = set()
    for key, target in truth.items():
        base_samples = base_results.get(key, {})
        full_samples = primary.get(key, {})
        base_primary = {
            sample_id: sample
            for sample_id, sample in base_samples.items()
            if ".p2" not in sample_id.split(".out", 1)[0]
        }
        support = Counter(
            module.hashable(sample["solution"])
            for sample in base_primary.values()
        )
        support_counts = sorted(support.values(), reverse=True)
        c1 = support_counts[0] if support_counts else 0
        c2 = support_counts[1] if len(support_counts) > 1 else 0
        if c1 <= strict_gate_threshold:
            eligible_tasks.add(key.rsplit("_", 1)[0])
        base_ranked = module.ranked_kgmon(base_samples)
        full_ranked = module.ranked_kgmon(full_samples)
        base_ranks = [
            rank
            for rank, (_, grid) in enumerate(base_ranked, 1)
            if np.array_equal(np.asarray(grid), target)
        ]
        full_ranks = [
            rank
            for rank, (_, grid) in enumerate(full_ranked, 1)
            if np.array_equal(np.asarray(grid), target)
        ]
        diagnostics[key] = {
            "base_candidates": len(base_ranked),
            "full_candidates": len(full_ranked),
            "base_truth_ranks": base_ranks,
            "full_truth_ranks": full_ranks,
            "truth_newly_in_pool": not base_ranks and bool(full_ranks),
            "truth_newly_top2": (
                not any(rank <= 2 for rank in base_ranks)
                and any(rank <= 2 for rank in full_ranks)
            ),
            "base_c1": c1,
            "base_c2": c2,
            "strict_gate_eligible": (
                key.rsplit("_", 1)[0] in eligible_tasks
            ),
        }
    extra_files = [
        path
        for path in (ROOT_OUT / "inference_outputs").iterdir()
        if ".x" in path.name
    ]
    telemetry = []
    telemetry_path = ROOT_OUT / "telemetry.jsonl"
    if telemetry_path.is_file():
        telemetry = [
            json.loads(line)
            for line in telemetry_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    timed_out_tasks = sorted(
        {
            row["task"]
            for row in telemetry
            if row.get("pass_name") == "A" and row.get("timed_out")
        }
    )
    completed_a_tasks = sorted(
        {
            row["task"]
            for row in telemetry
            if row.get("pass_name") == "A"
        }
    )
    strict_gate_gained = [
        key
        for key in gained
        if key.rsplit("_", 1)[0] in eligible_tasks
    ]
    strict_gate_lost = [
        key
        for key in lost
        if key.rsplit("_", 1)[0] in eligible_tasks
    ]
    checks = {
        "extra_view_files_present": bool(extra_files),
        "all_tasks_present": set(control) == set(TASKS),
        "zero_output_losses": not lost,
        "net_new_output": len(gained) >= 1,
        "all_target_tasks_completed": set(completed_a_tasks) == set(TASKS),
        "no_budget_timeouts": not timed_out_tasks,
        "strict_gate_gain_present": bool(strict_gate_gained),
        "strict_gate_zero_losses": not strict_gate_lost,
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
        "experiment_id": "ARC2_EXTRA_VIEWS_FAILURE_PANEL",
        "tasks": list(TASKS),
        "candidate_files": len(
            [
                path
                for path in (ROOT_OUT / "inference_outputs").iterdir()
                if path.is_file()
            ]
        ),
        "extra_view_files": len(extra_files),
        "completed_a_tasks": completed_a_tasks,
        "timed_out_tasks": timed_out_tasks,
        "strict_gate": {
            "threshold_c1_lte": strict_gate_threshold,
            "eligible_tasks": sorted(eligible_tasks),
            "ineligible_tasks": sorted(set(TASKS) - eligible_tasks),
            "gained": strict_gate_gained,
            "lost": strict_gate_lost,
        },
        "control": {
            "score": control_score,
            "task_units": control_score * len(TASKS) / 100.0,
            "solved": sorted(control_solved),
        },
        "extra_views": {
            "score": treatment_score,
            "task_units": treatment_score * len(TASKS) / 100.0,
            "delta_points": treatment_score - control_score,
            "gained": gained,
            "lost": lost,
            "diagnostics": diagnostics,
        },
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "advance_forced_extra_views"
            if all(checks.values())
            else (
                "reject_forced_all_policy_retain_confidence_gated_hypothesis"
                if gained and not lost
                else "reject_forced_extra_views"
            )
        ),
        "claim_boundary": (
            "Paired local candidate-generation panel on existing known failures. "
            "No hidden-score estimate and no dev authorization."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stage",
        choices=("prepare", "run", "audit", "all"),
        default="all",
    )
    parser.add_argument("--minutes", type=int, default=60)
    args = parser.parse_args()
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
