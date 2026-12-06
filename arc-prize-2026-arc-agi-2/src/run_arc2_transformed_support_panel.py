"""Build and run a transformed ARC2 panel for cross-seed support validation.

The script is local-only. It creates a deterministic transformed task panel,
runs two NVARC TTT seed configurations serially on one GPU worker, and audits
the directional cross-seed support selector. It never calls Kaggle or submits.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(LOCAL_WORK) not in sys.path:
    sys.path.insert(0, str(LOCAL_WORK))

from audit_nvarc_candidates import (  # noqa: E402
    paired_bootstrap,
    score_outputs,
)
from audit_arc2_pixel_consensus import pixel_consensus  # noqa: E402

PANEL_ROOT = Path(
    os.getenv(
        "ARCX_PANEL_ROOT",
        str(ROOT / "research" / "transformed_support_panel"),
    )
)
INPUT_DIR = PANEL_ROOT / "input"
OUTPUT = Path(
    os.getenv(
        "ARCX_OUTPUT",
        str(
            ROOT
            / "research"
            / "ARC2_TRANSFORMED_SUPPORT_PANEL_20261031.json"
        ),
    )
)
MODEL_DIR = ROOT / "models" / "qwen3_4b_grids15_sft139"
SOURCE_TASKS = tuple(
    task.strip()
    for task in os.getenv(
        "ARCX_SOURCE_TASKS",
        "800d221b,28a6681f,dd6b8c4b",
    ).split(",")
    if task.strip()
)

SEED_RUNS = {
    "x": {
        "train": 101,
        "lora": 1042,
        "eval": 1002,
    },
    "y": {
        "train": 211,
        "lora": 2042,
        "eval": 2002,
    },
}


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def transform_grid(
    grid: list[list[int]],
    *,
    rotation: int,
    transpose: bool,
    color_map: list[int],
) -> list[list[int]]:
    value = np.asarray(grid, dtype=int)
    if transpose:
        value = value.T
    value = np.rot90(value, rotation)
    remapped = np.asarray(color_map, dtype=int)[value]
    return remapped.tolist()


def prepare_panel(
    *,
    transform_salt: str = "transformed-support",
) -> dict:
    challenges = json.loads(
        (
            ROOT / "input" / "arc-agi_evaluation_challenges.json"
        ).read_text(encoding="utf-8")
    )
    solutions = json.loads(
        (
            ROOT / "input" / "arc-agi_evaluation_solutions.json"
        ).read_text(encoding="utf-8")
    )
    missing = sorted(set(SOURCE_TASKS) - set(challenges))
    if missing:
        raise RuntimeError(f"panel tasks missing: {missing}")

    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    transformed_challenges = {}
    transformed_solutions = {}
    manifest = []
    for source_task in SOURCE_TASKS:
        digest = hashlib.sha256(
            f"{transform_salt}|{source_task}".encode("utf-8")
        ).digest()
        rotation = digest[0] % 4
        transpose = bool(digest[1] & 1)
        rng = np.random.RandomState(
            int.from_bytes(digest[:8], "big") % (2**32)
        )
        color_map = rng.permutation(10).tolist()
        if color_map == list(range(10)):
            color_map = color_map[::-1]
        transformed_id = "tx" + _hash(source_task)[:10]
        task = challenges[source_task]
        transformed_challenges[transformed_id] = {
            "train": [
                {
                    "input": transform_grid(
                        pair["input"],
                        rotation=rotation,
                        transpose=transpose,
                        color_map=color_map,
                    ),
                    "output": transform_grid(
                        pair["output"],
                        rotation=rotation,
                        transpose=transpose,
                        color_map=color_map,
                    ),
                }
                for pair in task["train"]
            ],
            "test": [
                {
                    "input": transform_grid(
                        item["input"],
                        rotation=rotation,
                        transpose=transpose,
                        color_map=color_map,
                    )
                }
                for item in task["test"]
            ],
        }
        transformed_solutions[transformed_id] = [
            transform_grid(
                grid,
                rotation=rotation,
                transpose=transpose,
                color_map=color_map,
            )
            for grid in solutions[source_task]
        ]
        manifest.append(
            {
                "source_task": source_task,
                "transformed_task": transformed_id,
                "rotation_ccw_quarters": rotation,
                "transpose_before_rotation": transpose,
                "color_map": color_map,
                "outputs": len(task["test"]),
            }
        )

    challenge_path = (
        INPUT_DIR / "arc-agi_evaluation_challenges.json"
    )
    solution_path = (
        INPUT_DIR / "arc-agi_evaluation_solutions.json"
    )
    challenge_path.write_text(
        json.dumps(transformed_challenges),
        encoding="utf-8",
    )
    solution_path.write_text(
        json.dumps(transformed_solutions),
        encoding="utf-8",
    )
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_tasks": list(SOURCE_TASKS),
        "transformed_tasks": len(transformed_challenges),
        "outputs": sum(
            len(task["test"])
            for task in transformed_challenges.values()
        ),
        "manifest": manifest,
        "challenge_path": str(challenge_path.resolve()),
        "solution_path": str(solution_path.resolve()),
    }
    (PANEL_ROOT / "manifest.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def _run_seed(
    seed_name: str,
    minutes: int,
    *,
    task_ids: list[str] | None = None,
) -> dict:
    seed = SEED_RUNS[seed_name]
    run_root = PANEL_ROOT / f"run_{seed_name}"
    output_dir = run_root / "inference_outputs"
    flags_dir = run_root / "flags"
    telemetry = run_root / "telemetry.jsonl"
    log_path = run_root / "run.log"
    for path in (run_root, output_dir, flags_dir):
        path.mkdir(parents=True, exist_ok=True)
    end_time = time.time() + minutes * 60
    env = dict(os.environ)
    manifest = json.loads(
        (PANEL_ROOT / "manifest.json").read_text(encoding="utf-8")
    )
    selected_tasks = (
        list(task_ids)
        if task_ids is not None
        else [
            item["transformed_task"]
            for item in manifest["manifest"]
        ]
    )
    if not selected_tasks:
        raise RuntimeError("seed run requires at least one task")
    manifest_tasks = {
        item["transformed_task"] for item in manifest["manifest"]
    }
    unknown_tasks = sorted(set(selected_tasks) - manifest_tasks)
    if unknown_tasks:
        raise RuntimeError(
            f"seed run contains unknown tasks: {unknown_tasks}"
        )
    env.update(
        {
            "ARC_N_WORKERS": "1",
            "ARC_COMMIT_TASKS": ",".join(selected_tasks),
            "ARC_TEST_PATH": str(
                INPUT_DIR / "arc-agi_evaluation_challenges.json"
            ),
            "ARC_MODEL_PATH": str(MODEL_DIR),
            "ARC_OUT_DIR": str(output_dir),
            "ARC_TELEMETRY": str(telemetry),
            "ARC_FLAG_DIR": str(flags_dir),
            "ARC_A_TRAIN_SEED": str(seed["train"]),
            "ARC_A_LORA_SEED": str(seed["lora"]),
            "ARC_A_EVAL_SEED": str(seed["eval"]),
            "ARC_B_TRAIN_SEED": str(seed["train"] + 5000),
            "ARC_B_LORA_SEED": str(seed["lora"] + 5000),
            "ARC_B_EVAL_SEED": str(seed["eval"] + 5000),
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
    command = [
        sys.executable,
        str(LOCAL_WORK / "starter.py"),
        "--end-time",
        str(end_time),
    ]
    started = time.time()
    with log_path.open("a", encoding="utf-8") as handle:
        subprocess.run(
            command,
            cwd=LOCAL_WORK,
            env=env,
            stdout=handle,
            stderr=subprocess.STDOUT,
            check=True,
        )
    files = sorted(output_dir.glob("*"))
    if not files:
        raise RuntimeError(f"seed {seed_name} produced no candidate files")
    return {
        "seed_name": seed_name,
        "seeds": seed,
        "minutes_budget": minutes,
        "elapsed_seconds": time.time() - started,
        "candidate_files": len(files),
        "output_dir": str(output_dir.resolve()),
        "log_path": str(log_path.resolve()),
        "telemetry_path": str(telemetry.resolve()),
    }


def _submission_with_fallback(
    data,
    selected: dict[str, list[np.ndarray]],
) -> dict:
    submission = data.get_submission(selected)
    data.complete_submission_with_fallback(selected, submission)
    data.assert_submission_complete(submission)
    return submission


def _attempts(
    submission: dict,
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    return {
        f"{task}_{index}": (
            np.asarray(output["attempt_1"]),
            np.asarray(output["attempt_2"]),
        )
        for task, outputs in submission.items()
        for index, output in enumerate(outputs)
    }


def _load_run(seed_name: str):
    from arc_decoder import ArcDecoder
    from arc_loader import ArcDataset

    challenge_path = (
        INPUT_DIR / "arc-agi_evaluation_challenges.json"
    )
    solution_path = (
        INPUT_DIR / "arc-agi_evaluation_solutions.json"
    )
    data = ArcDataset.from_file(challenge_path).load_replies(
        solution_path
    )
    decoder = ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(
        str(PANEL_ROOT / f"run_{seed_name}" / "inference_outputs")
    )
    primary, _secondary = decoder.split_passes(
        decoder.decoded_results
    )
    score_kgmon = __import__("arc_decoder").score_kgmon
    selected = {
        key: [np.asarray(grid) for grid in score_kgmon(samples)]
        for key, samples in primary.items()
    }
    submission = _submission_with_fallback(data, selected)
    return data, primary, submission


def _candidate_contains(
    samples: dict,
    grid: np.ndarray,
) -> bool:
    return any(
        np.array_equal(np.asarray(sample["solution"]), grid)
        for sample in samples.values()
    )


def evaluate_runs() -> dict:
    from arc_decoder import score_kgmon

    data, primary_x, submission_x = _load_run("x")
    _, primary_y, submission_y = _load_run("y")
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
    weights = {
        f"{task}_{index}": 1.0 / len(outputs)
        for task, outputs in solutions.items()
        for index in range(len(outputs))
    }
    task_count = len(solutions)
    attempts_x = _attempts(submission_x)
    attempts_y = _attempts(submission_y)

    def evaluate(control, candidates, pool, name):
        selected = dict(control)
        changes = []
        for key, (attempt1, attempt2) in control.items():
            if key not in candidates or not candidates[key]:
                continue
            candidate = np.asarray(candidates[key][0])
            if (
                np.array_equal(candidate, attempt1)
                or np.array_equal(candidate, attempt2)
                or not _candidate_contains(pool.get(key, {}), candidate)
            ):
                continue
            selected[key] = (attempt1, candidate)
            changes.append(
                {
                    "output_key": key,
                    "candidate_source_rank": 1,
                    "support_pool_contains": True,
                    "candidate_correct": bool(
                        np.array_equal(candidate, truth[key])
                    ),
                    "attempt1_correct": bool(
                        np.array_equal(attempt1, truth[key])
                    ),
                    "attempt2_correct": bool(
                        np.array_equal(attempt2, truth[key])
                    ),
                }
            )
        baseline_score, baseline_solved = score_outputs(
            {key: list(value) for key, value in control.items()},
            truth,
            weights,
            task_count,
        )
        score, solved = score_outputs(
            {key: list(value) for key, value in selected.items()},
            truth,
            weights,
            task_count,
        )
        return {
            "name": name,
            "control_score": baseline_score,
            "score": score,
            "delta_points": score - baseline_score,
            "gained": sorted(solved - baseline_solved),
            "lost": sorted(baseline_solved - solved),
            "changes": changes,
            "bootstrap": paired_bootstrap(
                solved,
                baseline_solved,
                weights,
                task_count,
                iterations=20_000,
            ),
        }

    x_candidates = {
        key: score_kgmon(samples)
        for key, samples in primary_x.items()
    }
    y_candidates = {
        key: score_kgmon(samples)
        for key, samples in primary_y.items()
    }
    oracle_x = sorted(
        key
        for key, samples in primary_x.items()
        if any(
            np.array_equal(np.asarray(sample["solution"]), truth[key])
            for sample in samples.values()
        )
    )
    oracle_y = sorted(
        key
        for key, samples in primary_y.items()
        if any(
            np.array_equal(np.asarray(sample["solution"]), truth[key])
            for sample in samples.values()
        )
    )
    oracle_union = sorted(set(oracle_x) | set(oracle_y))
    x_solved = {
        key
        for key, attempts in attempts_x.items()
        if any(np.array_equal(grid, truth[key]) for grid in attempts)
    }
    y_solved = {
        key
        for key, attempts in attempts_y.items()
        if any(np.array_equal(grid, truth[key]) for grid in attempts)
    }
    x_recoverable = sorted(set(oracle_union) - x_solved)
    y_recoverable = sorted(set(oracle_union) - y_solved)
    recoverable_oracle = sorted(
        set(x_recoverable) | set(y_recoverable)
    )
    x_to_y = evaluate(attempts_x, y_candidates, primary_x, "x_control")
    y_to_x = evaluate(attempts_y, x_candidates, primary_y, "y_control")

    consensus_selected = {}
    consensus_changes = []
    for key, (attempt1, attempt2) in attempts_x.items():
        # Use the KGMon top two from each pass. Consensus ignores candidates
        # whose shape differs from the incumbent attempt 2.
        ranked_candidates = []
        for pool in (primary_x, primary_y):
            if key not in pool:
                continue
            for grid in score_kgmon(pool[key])[:2]:
                ranked_candidates.append(np.asarray(grid))
        replacement = pixel_consensus(
            ranked_candidates,
            attempt2,
            include_attempt2=False,
            weighted=False,
        )
        if (
            np.array_equal(replacement, attempt1)
            or np.array_equal(replacement, attempt2)
        ):
            consensus_selected[key] = (attempt1, attempt2)
        else:
            consensus_selected[key] = (attempt1, replacement)
            consensus_changes.append(
                {
                    "output_key": key,
                    "candidate_correct": bool(
                        np.array_equal(replacement, truth[key])
                    ),
                    "attempt1_correct": bool(
                        np.array_equal(attempt1, truth[key])
                    ),
                    "attempt2_correct": bool(
                        np.array_equal(attempt2, truth[key])
                    ),
                }
            )
    consensus_score, consensus_solved = score_outputs(
        {
            key: list(value)
            for key, value in consensus_selected.items()
        },
        truth,
        weights,
        task_count,
    )
    consensus = {
        "control": "x",
        "control_score": x_to_y["control_score"],
        "score": consensus_score,
        "delta_points": consensus_score - x_to_y["control_score"],
        "gained": sorted(consensus_solved - set(
            key
            for key, value in attempts_x.items()
            if any(np.array_equal(grid, truth[key]) for grid in value)
        )),
        "lost": sorted(set(
            key
            for key, value in attempts_x.items()
            if any(np.array_equal(grid, truth[key]) for grid in value)
        ) - consensus_solved),
        "changed_outputs": len(consensus_changes),
        "correct_replacements": sum(
            row["candidate_correct"] for row in consensus_changes
        ),
        "changes": consensus_changes,
    }

    checks = {
        "panel_has_four_outputs": len(truth) == 4,
        "panel_has_oracle_candidate": bool(oracle_union),
        "panel_has_recoverable_oracle": bool(recoverable_oracle),
        "directional_has_recoverable_oracle": bool(
            recoverable_oracle
        ),
        "consensus_has_recoverable_oracle": bool(x_recoverable),
        "x_control_complete": set(attempts_x) == set(truth),
        "y_control_complete": set(attempts_y) == set(truth),
        "x_to_y_no_loss": not x_to_y["lost"],
        "y_to_x_no_loss": not y_to_x["lost"],
        "at_least_one_direction_gains": bool(
            x_to_y["gained"] or y_to_x["gained"]
        ),
        "pixel_consensus_no_loss": not consensus["lost"],
        "pixel_consensus_gains": bool(consensus["gained"]),
    }
    directional_pass = all(
        checks[key]
        for key in (
            "panel_has_four_outputs",
            "x_control_complete",
            "y_control_complete",
            "x_to_y_no_loss",
            "y_to_x_no_loss",
            "at_least_one_direction_gains",
            "directional_has_recoverable_oracle",
        )
    )
    consensus_pass = all(
        checks[key]
        for key in (
            "panel_has_four_outputs",
            "x_control_complete",
            "pixel_consensus_no_loss",
            "pixel_consensus_gains",
            "consensus_has_recoverable_oracle",
        )
    )
    if not recoverable_oracle:
        decision = "inconclusive_no_recoverable_oracle"
    elif directional_pass and consensus_pass:
        decision = "advance_both_mechanisms"
    elif consensus_pass:
        decision = "advance_pixel_consensus_only"
    elif directional_pass:
        decision = "advance_directional_support_only"
    else:
        decision = "kill_transformed_support_mechanisms"
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_TRANSFORMED_SUPPORT_PANEL",
        "input_dir": str(INPUT_DIR.resolve()),
        "outputs": len(truth),
        "directions": {
            "x_to_y": x_to_y,
            "y_to_x": y_to_x,
        },
        "oracle": {
            "x": oracle_x,
            "y": oracle_y,
            "union": oracle_union,
            "x_solved": sorted(x_solved),
            "y_solved": sorted(y_solved),
            "x_recoverable": x_recoverable,
            "y_recoverable": y_recoverable,
            "recoverable": recoverable_oracle,
        },
        "pixel_consensus": consensus,
        "checks": checks,
        "decision": decision,
        "claim_boundary": (
            "Four-output transformed mechanism panel. It is not a hidden-"
            "score estimate and does not authorize a dev or submission."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--prepare-only",
        action="store_true",
    )
    parser.add_argument(
        "--audit-only",
        action="store_true",
    )
    parser.add_argument("--minutes", type=int, default=90)
    args = parser.parse_args()
    manifest = prepare_panel()
    print(json.dumps(manifest, indent=2), flush=True)
    if args.prepare_only:
        return
    manifest["runs"] = []
    if not args.audit_only:
        for seed_name in SEED_RUNS:
            print(f"starting seed run {seed_name}", flush=True)
            run = _run_seed(seed_name, args.minutes)
            manifest["runs"].append(run)
            print(json.dumps(run, indent=2), flush=True)
    report = evaluate_runs()
    report["panel"] = manifest
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
