"""Screen and confirm the frozen ARC2 q=0.4 rank-fusion policy locally."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)
for path in (ROOT / "src", LOCAL_WORK):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import run_arc2_transformed_support_panel as transformed_panel  # noqa: E402
import run_arc2_screen_confirm_support_panel as screen_panel  # noqa: E402
from audit_arc2_cross_architecture_pool import (  # noqa: E402
    _read_json,
    output_weights,
    paired_bootstrap,
    score_outputs,
    task_fold,
    task_score_map,
)

PLAN_PATH = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc2_rank_fusion_q04_stress_panel.json"
)
PANEL_ROOT = ROOT / "research" / "rank_fusion_stress_panel"
OUTPUT = (
    ROOT
    / "research"
    / "ARC2_RANK_FUSION_Q04_STRESS_PANEL_20261031.json"
)
SELECTION = PANEL_ROOT / "stage_x_selection.json"
STRESS_MANIFEST = PANEL_ROOT / "stress_manifest.json"
SOURCE_AUDIT = PANEL_ROOT / "source_selection_audit.json"


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _marker(seed_name: str) -> Path:
    return PANEL_ROOT / f"run_{seed_name}" / "stage_complete.json"


def _configure(plan: dict) -> None:
    transformed_panel.PANEL_ROOT = PANEL_ROOT
    transformed_panel.INPUT_DIR = PANEL_ROOT / "input"
    transformed_panel.SOURCE_TASKS = tuple(plan["input_panel"]["source_tasks"])


def _truth_and_weights() -> tuple[dict, dict]:
    solutions = _read_json(
        transformed_panel.INPUT_DIR
        / "arc-agi_evaluation_solutions.json"
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    return truth, output_weights(solutions)


def _attempts(submission: dict) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    return {
        f"{task}_{index}": (
            np.asarray(output["attempt_1"]),
            np.asarray(output["attempt_2"]),
        )
        for task, outputs in submission.items()
        for index, output in enumerate(outputs)
    }


def select_gain_tasks(
    evaluation: dict,
    *,
    task_cap: int = 4,
    minimum_tasks: int = 2,
) -> tuple[list[str], str]:
    if evaluation["fused"]["lost"]:
        return [], "kill_seed_x_rank_fusion_loss"
    tasks = sorted(
        task
        for task, delta in evaluation["task_deltas"].items()
        if delta > 0
    )[:task_cap]
    if len(tasks) < minimum_tasks:
        return [], "inconclusive_fewer_than_two_seed_x_gain_tasks"
    return tasks, "ready_for_seed_y"


def _evaluate_seed(seed_name: str) -> dict:
    from arc_decoder import ArcDecoder, score_kgmon
    from arc_loader import ArcDataset

    data = ArcDataset.from_file(
        transformed_panel.INPUT_DIR
        / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        transformed_panel.INPUT_DIR
        / "arc-agi_evaluation_solutions.json"
    )
    decoder = ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(
        str(PANEL_ROOT / f"run_{seed_name}" / "inference_outputs")
    )
    primary, _secondary = decoder.split_passes(decoder.decoded_results)
    primary_selection = {
        key: [np.asarray(grid) for grid in score_kgmon(samples)]
        for key, samples in primary.items()
    }
    primary_submission = data.get_submission(primary_selection)
    data.complete_submission_with_fallback(
        primary_selection,
        primary_submission,
    )
    data.assert_submission_complete(primary_submission)

    fused_selection = decoder.run_rank_fusion_selection_algo(
        quantile=0.4
    )
    fused_submission = data.get_submission(fused_selection)
    data.complete_submission_with_fallback(
        fused_selection,
        fused_submission,
    )
    data.assert_submission_complete(fused_submission)

    truth, weights = _truth_and_weights()
    task_count = len(
        {key.rsplit("_", 1)[0] for key in truth}
    )
    primary_attempts = _attempts(primary_submission)
    fused_attempts = _attempts(fused_submission)
    primary_score, primary_solved = score_outputs(
        {
            key: list(value)
            for key, value in primary_attempts.items()
        },
        truth,
        weights,
        task_count,
    )
    fused_score, fused_solved = score_outputs(
        {
            key: list(value)
            for key, value in fused_attempts.items()
        },
        truth,
        weights,
        task_count,
    )
    primary_by_task = task_score_map(primary_solved, weights)
    fused_by_task = task_score_map(fused_solved, weights)
    task_ids = sorted(
        {key.rsplit("_", 1)[0] for key in truth}
    )
    task_deltas = {
        task: fused_by_task.get(task, 0.0)
        - primary_by_task.get(task, 0.0)
        for task in task_ids
    }
    gains = sorted(fused_solved - primary_solved)
    losses = sorted(primary_solved - fused_solved)
    changed = sorted(
        key
        for key in primary_attempts
        if not (
            np.array_equal(
                primary_attempts[key][0],
                fused_attempts[key][0],
            )
            and np.array_equal(
                primary_attempts[key][1],
                fused_attempts[key][1],
            )
        )
    )
    return {
        "seed": seed_name,
        "control": {
            "score": primary_score,
            "solved": sorted(primary_solved),
        },
        "fused": {
            "score": fused_score,
            "delta_points": fused_score - primary_score,
            "solved": sorted(fused_solved),
            "gained": gains,
            "lost": losses,
            "changed_outputs": changed,
            "bootstrap": paired_bootstrap(
                fused_solved,
                primary_solved,
                weights,
                task_count,
                iterations=20_000,
            ),
        },
        "task_deltas": task_deltas,
        "task_folds": {
            str(fold): sorted(
                task
                for task in task_ids
                if task_fold(task, 5) == fold
            )
            for fold in range(5)
        },
    }


def prepare() -> dict:
    plan = _read_json(PLAN_PATH)
    _configure(plan)
    source_audit = screen_panel.validate_source_selection(
        {
            **plan,
            "source_tasks": plan["input_panel"]["source_tasks"],
        }
    )
    _write_json(SOURCE_AUDIT, source_audit)
    manifest = transformed_panel.prepare_panel(
        transform_salt=plan["input_panel"]["transform_salt"]
    )
    challenge_path = (
        transformed_panel.INPUT_DIR
        / "arc-agi_evaluation_challenges.json"
    )
    challenges = json.loads(challenge_path.read_text(encoding="utf-8"))
    counts = {
        item["transformed_task"]: len(
            challenges[item["transformed_task"]]["train"]
        )
        for item in manifest["manifest"]
    }
    for item in manifest["manifest"]:
        item["original_train_count"] = counts[item["transformed_task"]]
    stressed, stress_report = screen_panel.apply_demo_stress(
        challenges,
        manifest,
        salt=plan["input_panel"]["transform_salt"],
    )
    challenge_path.write_text(
        json.dumps(stressed),
        encoding="utf-8",
    )
    stress_report.update(
        {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "challenge_sha256": screen_panel._sha256(challenge_path),
            "solution_sha256": screen_panel._sha256(
                transformed_panel.INPUT_DIR
                / "arc-agi_evaluation_solutions.json"
            ),
        }
    )
    _write_json(STRESS_MANIFEST, stress_report)
    return {
        "plan": plan,
        "manifest": manifest,
        "source_audit": source_audit,
        "stress_manifest": stress_report,
    }


def run_x(minutes: int) -> dict:
    plan = _read_json(PLAN_PATH)
    _configure(plan)
    marker = _marker("x")
    if not marker.exists():
        run = transformed_panel._run_seed("x", minutes)
        _write_json(
            marker,
            {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "run": run,
            },
        )
    evaluation = _evaluate_seed("x")
    selected_tasks, status = select_gain_tasks(evaluation)
    selection = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "seed": "x",
        "evaluation": evaluation,
        "selected_tasks": selected_tasks,
        "status": status,
        "plan_sha256": screen_panel._sha256(PLAN_PATH),
    }
    _write_json(SELECTION, selection)
    return selection


def run_y(minutes: int) -> dict:
    selection = _read_json(SELECTION)
    if selection.get("plan_sha256") != screen_panel._sha256(PLAN_PATH):
        raise RuntimeError("plan changed after seed-X selection")
    tasks = list(selection["selected_tasks"])
    if not tasks:
        raise RuntimeError("seed Y requires selected tasks")
    plan = _read_json(PLAN_PATH)
    _configure(plan)
    marker = _marker("y")
    if not marker.exists():
        run = transformed_panel._run_seed(
            "y",
            minutes,
            task_ids=tasks,
        )
        _write_json(
            marker,
            {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "run": run,
                "task_ids": tasks,
            },
        )
    return _read_json(marker)


def audit() -> dict:
    plan = _read_json(PLAN_PATH)
    _configure(plan)
    selection = _read_json(SELECTION)
    if not selection["selected_tasks"]:
        report = {
            "schema_version": 1,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "experiment_id": "ARC2_RANK_FUSION_Q04_STRESS_PANEL",
            "decision": selection["status"],
            "selection": selection,
        }
        _write_json(OUTPUT, report)
        return report

    all_y = _evaluate_seed("y")
    selected = set(selection["selected_tasks"])
    truth, weights = _truth_and_weights()
    task_count = len(selected)
    primary_attempts = {}
    fused_attempts = {}
    # Re-evaluate in the selected subset using the already-proven helper.
    from arc_decoder import ArcDecoder, score_kgmon
    from arc_loader import ArcDataset

    data = ArcDataset.from_file(
        transformed_panel.INPUT_DIR
        / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        transformed_panel.INPUT_DIR
        / "arc-agi_evaluation_solutions.json"
    )
    decoder = ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(
        str(PANEL_ROOT / "run_y" / "inference_outputs")
    )
    primary, _ = decoder.split_passes(decoder.decoded_results)
    primary_selection = {
        key: [np.asarray(grid) for grid in score_kgmon(samples)]
        for key, samples in primary.items()
    }
    primary_submission = data.get_submission(primary_selection)
    data.complete_submission_with_fallback(
        primary_selection,
        primary_submission,
    )
    data.assert_submission_complete(primary_submission)
    fused_selection = decoder.run_rank_fusion_selection_algo(quantile=0.4)
    fused_submission = data.get_submission(fused_selection)
    data.complete_submission_with_fallback(
        fused_selection,
        fused_submission,
    )
    data.assert_submission_complete(fused_submission)
    primary_attempts_all = _attempts(primary_submission)
    fused_attempts_all = _attempts(fused_submission)
    for key in truth:
        if key.rsplit("_", 1)[0] not in selected:
            continue
        primary_attempts[key] = primary_attempts_all[key]
        fused_attempts[key] = fused_attempts_all[key]
    subset_truth = {key: truth[key] for key in primary_attempts}
    subset_weights = {key: weights[key] for key in primary_attempts}
    primary_score, primary_solved = score_outputs(
        {
            key: list(value)
            for key, value in primary_attempts.items()
        },
        subset_truth,
        subset_weights,
        task_count,
    )
    fused_score, fused_solved = score_outputs(
        {
            key: list(value)
            for key, value in fused_attempts.items()
        },
        subset_truth,
        subset_weights,
        task_count,
    )
    gained = sorted(fused_solved - primary_solved)
    lost = sorted(primary_solved - fused_solved)
    unsolved_primary = sorted(
        key
        for key, guesses in primary_attempts.items()
        if not any(
            np.array_equal(grid, subset_truth[key])
            for grid in guesses
        )
    )
    bootstrap = paired_bootstrap(
        fused_solved,
        primary_solved,
        subset_weights,
        task_count,
        iterations=20_000,
    )
    if lost:
        decision = "kill_rank_fusion_loss"
    elif gained and bootstrap["bootstrap_95_ci_points"][0] >= 0:
        decision = "advance_to_larger_independent_panel_no_dev"
    elif unsolved_primary:
        decision = "kill_no_replication"
    else:
        decision = "inconclusive_seed_y_primary_solved_all"
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "experiment_id": "ARC2_RANK_FUSION_Q04_STRESS_PANEL",
        "selection": selection,
        "seed_y_full": all_y,
        "seed_y_confirmation": {
            "task_ids": sorted(selected),
            "control_score": primary_score,
            "control_solved": sorted(primary_solved),
            "fused_score": fused_score,
            "fused_solved": sorted(fused_solved),
            "delta_points": fused_score - primary_score,
            "gained": gained,
            "lost": lost,
            "primary_unsolved": unsolved_primary,
            "bootstrap": bootstrap,
        },
        "decision": decision,
        "claim_boundary": (
            "Prospective local stress panel for the frozen q=0.4 policy. "
            "No dev or hidden-score claim."
        ),
    }
    _write_json(OUTPUT, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stage",
        choices=("prepare", "x", "y", "audit", "all"),
        default="all",
    )
    parser.add_argument("--x-minutes", type=int, default=120)
    parser.add_argument("--y-minutes", type=int, default=90)
    args = parser.parse_args()
    prepared = prepare()
    if args.stage == "prepare":
        print(json.dumps(prepared["manifest"], indent=2))
        return
    if args.stage in ("x", "all"):
        selection = run_x(args.x_minutes)
        print(json.dumps(selection, indent=2))
        if not selection["selected_tasks"]:
            print(json.dumps(audit(), indent=2))
            return
    if args.stage in ("y", "all"):
        print(json.dumps(run_y(args.y_minutes), indent=2))
    if args.stage in ("audit", "all"):
        print(json.dumps(audit(), indent=2))
        print("wrote", OUTPUT)


if __name__ == "__main__":
    main()
