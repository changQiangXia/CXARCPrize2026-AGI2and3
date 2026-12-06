"""Run a local screen-then-confirm panel for ARC2 candidate consensus.

Seed X screens for outputs where a recoverable A/B candidate exists.
Seed Y then confirms the frozen three-of-four rule on task-disjoint new runs.
The script is local-only and never calls Kaggle.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
from datetime import datetime, timezone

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
from audit_arc2_cross_architecture_pool import (  # noqa: E402
    DEFAULT_ASTRA_AUDIT,
    DEFAULT_BASE_SUBMISSION,
    DEFAULT_SEED0,
    DEFAULT_SEED1,
    _read_json,
    attempts_from_submission,
    load_seed_pool,
    output_weights,
    paired_bootstrap,
    protected_astra_keys,
    score_outputs,
)
from audit_arc2_pixel_consensus import pixel_supermajority  # noqa: E402

PLAN_PATH = (
    ROOT
    / "research"
    / "experiments"
    / "plans"
    / "arc2_screen_confirm_support_panel.json"
)
PANEL_ROOT = ROOT / "research" / "screen_confirm_support_panel"
OUTPUT = (
    ROOT
    / "research"
    / "ARC2_SCREEN_CONFIRM_SUPPORT_PANEL_20261031.json"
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


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json_identity(value: dict) -> str:
    payload = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _panel_identity_sha256(plan: dict) -> str:
    manifest = _read_json(PANEL_ROOT / "manifest.json")
    return _json_identity(
        {
            "source_tasks": plan["source_tasks"],
            "outputs": manifest["outputs"],
            "manifest": manifest["manifest"],
            "transform_salt": plan["transform"]["salt"],
        }
    )


def _stress_identity_sha256() -> str:
    stress = _read_json(STRESS_MANIFEST)
    return _json_identity(
        {
            "salt": stress["salt"],
            "rows": stress["rows"],
            "challenge_sha256": stress["challenge_sha256"],
            "solution_sha256": stress["solution_sha256"],
        }
    )


def _source_audit_identity_sha256() -> str:
    audit = _read_json(SOURCE_AUDIT)
    return _json_identity(
        {
            "eligible_tasks": audit["eligible_tasks"],
            "eligible_outputs": audit["eligible_outputs"],
            "source_tasks": audit["source_tasks"],
        }
    )


def _configure_runner(plan: dict) -> None:
    transformed_panel.PANEL_ROOT = PANEL_ROOT
    transformed_panel.INPUT_DIR = PANEL_ROOT / "input"
    transformed_panel.SOURCE_TASKS = tuple(plan["source_tasks"])
    transformed_panel.SEED_RUNS = {
        "x": dict(plan["stage_x"]["seed"]),
        "y": dict(plan["stage_y"]["seed"]),
    }


def _marker(seed_name: str) -> Path:
    return PANEL_ROOT / f"run_{seed_name}" / "stage_complete.json"


def _load_adaptive_run(seed_name: str) -> dict:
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
    primary, secondary = decoder.split_passes(
        decoder.decoded_results
    )
    primary_ranked = {
        key: [np.asarray(grid) for grid in score_kgmon(samples)]
        for key, samples in primary.items()
    }
    secondary_ranked = {
        key: [np.asarray(grid) for grid in score_kgmon(samples)]
        for key, samples in secondary.items()
    }
    selected = {
        key: list(grids) for key, grids in primary_ranked.items()
    }
    submission = transformed_panel._submission_with_fallback(
        data,
        selected,
    )
    return {
        "data": data,
        "primary_ranked": primary_ranked,
        "secondary_ranked": secondary_ranked,
        "submission": submission,
        "attempts": transformed_panel._attempts(submission),
    }


def _task_of(output_key: str) -> str:
    return output_key.rsplit("_", 1)[0]


def apply_demo_stress(
    challenges: dict,
    panel_manifest: dict,
    *,
    salt: str,
) -> tuple[dict, dict]:
    stressed = copy.deepcopy(challenges)
    rows = []
    for item in panel_manifest["manifest"]:
        task = item["transformed_task"]
        examples = stressed[task]["train"]
        dropped_index = None
        if len(examples) >= 3:
            digest = hashlib.sha256(
                f"{salt}|drop|{item['source_task']}".encode("utf-8")
            ).digest()
            dropped_index = (
                int.from_bytes(digest[:8], "big") % len(examples)
            )
            examples.pop(dropped_index)
        if len(examples) < 2:
            raise RuntimeError(
                f"stress panel left too few demonstrations: {task}"
            )
        rows.append(
            {
                "source_task": item["source_task"],
                "transformed_task": task,
                "original_train_count": item.get(
                    "original_train_count",
                    len(examples) + (dropped_index is not None),
                ),
                "dropped_index": dropped_index,
                "remaining_train_count": len(examples),
            }
        )
    return stressed, {
        "schema_version": 1,
        "salt": salt,
        "rows": rows,
        "outputs": panel_manifest["outputs"],
        "claim_boundary": (
            "Deterministic withheld-demonstration stress panel; not an "
            "unbiased hidden-test sample."
        ),
    }


def validate_source_selection(plan: dict) -> dict:
    solutions = _read_json(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    base = attempts_from_submission(
        _read_json(DEFAULT_BASE_SUBMISSION)
    )
    protected = protected_astra_keys(_read_json(DEFAULT_ASTRA_AUDIT))
    pools = {
        0: load_seed_pool(DEFAULT_SEED0, "seed0"),
        1: load_seed_pool(DEFAULT_SEED1, "seed1"),
    }
    eligible_outputs = []
    for key in sorted(truth):
        if key in protected or key not in base:
            continue
        control_solved = any(
            np.array_equal(np.asarray(grid), truth[key])
            for grid in base[key]
        )
        oracle = any(
            any(
                np.array_equal(np.asarray(item.grid), truth[key])
                for item in pools[seed][key].ranked[:2]
            )
            for seed in (0, 1)
            if key in pools[seed]
        )
        if not control_solved and oracle:
            eligible_outputs.append(key)
    eligible_tasks = sorted(
        {_task_of(key) for key in eligible_outputs}
    )
    expected = sorted(plan["source_tasks"])
    if eligible_tasks != expected:
        raise RuntimeError(
            "source task list does not match public candidate recall rule: "
            f"expected={eligible_tasks}, registered={expected}"
        )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "rule": (
            "Non-protected public output is missed by the incumbent but "
            "appears in at least one complete archived NVARC seed pool."
        ),
        "eligible_tasks": eligible_tasks,
        "eligible_outputs": eligible_outputs,
        "source_tasks": expected,
        "checks": {
            "exact_task_list_match": True,
            "eligible_output_count": len(eligible_outputs),
        },
    }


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


def select_x_tasks(
    attempts: dict[str, tuple[np.ndarray, np.ndarray]],
    primary_ranked: dict[str, list[np.ndarray]],
    secondary_ranked: dict[str, list[np.ndarray]],
    truth: dict[str, np.ndarray],
    *,
    top_k: int,
    task_cap: int,
) -> dict:
    qualified = []
    for key in sorted(truth):
        if key not in attempts:
            continue
        control_solved = any(
            np.array_equal(np.asarray(grid), truth[key])
            for grid in attempts[key]
        )
        candidates = (
            primary_ranked.get(key, [])[:top_k]
            + secondary_ranked.get(key, [])[:top_k]
        )
        oracle = any(
            np.array_equal(np.asarray(grid), truth[key])
            for grid in candidates
        )
        if not control_solved and oracle:
            qualified.append(
                {
                    "output_key": key,
                    "task": _task_of(key),
                    "top4_a_oracle": any(
                        np.array_equal(np.asarray(grid), truth[key])
                        for grid in primary_ranked.get(key, [])[:top_k]
                    ),
                    "top4_b_oracle": any(
                        np.array_equal(np.asarray(grid), truth[key])
                        for grid in secondary_ranked.get(key, [])[:top_k]
                    ),
                }
            )
    tasks = sorted({row["task"] for row in qualified})[:task_cap]
    selected = set(tasks)
    return {
        "qualified_outputs": qualified,
        "selected_tasks": tasks,
        "selected_outputs": sorted(
            row["output_key"]
            for row in qualified
            if row["task"] in selected
        ),
        "task_cap": task_cap,
    }


def evaluate_y_confirmation(
    attempts: dict[str, tuple[np.ndarray, np.ndarray]],
    primary_ranked: dict[str, list[np.ndarray]],
    secondary_ranked: dict[str, list[np.ndarray]],
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    task_ids: list[str],
    *,
    protected: frozenset[str],
) -> dict:
    selected_tasks = set(task_ids)
    keys = sorted(
        key
        for key in truth
        if _task_of(key) in selected_tasks
    )
    subset_attempts = {key: attempts[key] for key in keys}
    subset_truth = {key: truth[key] for key in keys}
    subset_weights = {key: weights[key] for key in keys}

    baseline_score, baseline_solved = score_outputs(
        {
            key: list(value)
            for key, value in subset_attempts.items()
        },
        subset_truth,
        subset_weights,
        len(task_ids),
    )
    rule_attempts = {}
    changes = []
    for key, (attempt1, attempt2) in subset_attempts.items():
        if key in protected:
            rule_attempts[key] = (attempt1, attempt2)
            continue
        candidates = (
            primary_ranked.get(key, [])[:2]
            + secondary_ranked.get(key, [])[:2]
        )
        replacement = pixel_supermajority(
            candidates,
            attempt2,
            required_votes=3,
        )
        if (
            np.array_equal(replacement, attempt1)
            or np.array_equal(replacement, attempt2)
        ):
            rule_attempts[key] = (attempt1, attempt2)
            continue
        rule_attempts[key] = (attempt1, replacement)
        changes.append(
            {
                "output_key": key,
                "correct": bool(
                    np.array_equal(replacement, subset_truth[key])
                ),
                "attempt2_correct": bool(
                    np.array_equal(attempt2, subset_truth[key])
                ),
            }
        )
    rule_score, rule_solved = score_outputs(
        {
            key: list(value)
            for key, value in rule_attempts.items()
        },
        subset_truth,
        subset_weights,
        len(task_ids),
    )
    recoverable = []
    for key in keys:
        control_solved = any(
            np.array_equal(np.asarray(grid), subset_truth[key])
            for grid in subset_attempts[key]
        )
        candidates = (
            primary_ranked.get(key, [])[:2]
            + secondary_ranked.get(key, [])[:2]
        )
        oracle = any(
            np.array_equal(np.asarray(grid), subset_truth[key])
            for grid in candidates
        )
        if not control_solved and oracle:
            recoverable.append(key)
    gained = sorted(rule_solved - baseline_solved)
    lost = sorted(baseline_solved - rule_solved)
    bootstrap = paired_bootstrap(
        rule_solved,
        baseline_solved,
        subset_weights,
        len(task_ids),
        iterations=20_000,
    )
    if not recoverable:
        decision = "inconclusive_no_seed_y_recoverable_oracle"
    elif not lost and gained and bootstrap[
        "bootstrap_95_ci_points"
    ][0] >= 0:
        decision = "advance_to_larger_independent_panel_no_dev"
    else:
        decision = "kill_frozen_rule"
    return {
        "task_ids": task_ids,
        "outputs": len(keys),
        "control": {
            "score": baseline_score,
            "solved": sorted(baseline_solved),
        },
        "recoverable": recoverable,
        "rule": {
            "score": rule_score,
            "delta_points": rule_score - baseline_score,
            "solved": sorted(rule_solved),
            "gained": gained,
            "lost": lost,
            "changed_outputs": len(changes),
            "correct_replacements": sum(
                row["correct"] for row in changes
            ),
            "changed_attempt2_correct": sum(
                row["attempt2_correct"] for row in changes
            ),
            "changes": changes,
            "bootstrap": bootstrap,
        },
        "decision": decision,
    }


def prepare() -> dict:
    plan = _read_json(PLAN_PATH)
    _configure_runner(plan)
    source_audit = validate_source_selection(plan)
    _write_json(SOURCE_AUDIT, source_audit)
    manifest = transformed_panel.prepare_panel(
        transform_salt=plan["transform"]["salt"],
    )
    challenge_path = (
        transformed_panel.INPUT_DIR
        / "arc-agi_evaluation_challenges.json"
    )
    original_train_counts = {
        item["transformed_task"]: len(
            json.loads(challenge_path.read_text(encoding="utf-8"))[
                item["transformed_task"]
            ]["train"]
        )
        for item in manifest["manifest"]
    }
    for item in manifest["manifest"]:
        item["original_train_count"] = original_train_counts[
            item["transformed_task"]
        ]
    challenges = json.loads(challenge_path.read_text(encoding="utf-8"))
    stressed, stress_report = apply_demo_stress(
        challenges,
        manifest,
        salt=plan["transform"]["salt"],
    )
    challenge_path.write_text(
        json.dumps(stressed),
        encoding="utf-8",
    )
    stress_report.update(
        {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "challenge_sha256": _sha256(challenge_path),
            "solution_sha256": _sha256(
                transformed_panel.INPUT_DIR
                / "arc-agi_evaluation_solutions.json"
            ),
        }
    )
    _write_json(STRESS_MANIFEST, stress_report)
    return {
        "plan": plan,
        "manifest": manifest,
        "stress_manifest": stress_report,
        "source_selection_audit": source_audit,
    }


def run_x(minutes: int) -> dict:
    plan = _read_json(PLAN_PATH)
    _configure_runner(plan)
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
    loaded = _load_adaptive_run("x")
    truth, _weights = _truth_and_weights()
    selection = select_x_tasks(
        loaded["attempts"],
        loaded["primary_ranked"],
        loaded["secondary_ranked"],
        truth,
        top_k=2,
        task_cap=int(plan["stage_x"]["task_cap"]),
    )
    selection.update(
        {
            "schema_version": 1,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "seed": "x",
            "plan_sha256": _sha256(PLAN_PATH),
            "panel_identity_sha256": _panel_identity_sha256(plan),
            "stress_identity_sha256": _stress_identity_sha256(),
            "source_audit_identity_sha256": (
                _source_audit_identity_sha256()
            ),
            "status": (
                "ready_for_seed_y"
                if selection["selected_tasks"]
                else "inconclusive_no_seed_x_recoverable_oracle"
            ),
        }
    )
    _write_json(SELECTION, selection)
    return selection


def run_y(minutes: int) -> dict:
    selection = _read_json(SELECTION)
    if selection.get("plan_sha256") != _sha256(PLAN_PATH):
        raise RuntimeError("plan changed after seed-X selection")
    if selection.get("panel_identity_sha256") != _panel_identity_sha256(
        plan
    ):
        raise RuntimeError("panel changed after seed-X selection")
    if selection.get(
        "stress_identity_sha256"
    ) != _stress_identity_sha256():
        raise RuntimeError("stress panel changed after seed-X selection")
    if selection.get(
        "source_audit_identity_sha256"
    ) != _source_audit_identity_sha256():
        raise RuntimeError(
            "source-selection audit changed after seed-X selection"
        )
    tasks = list(selection["selected_tasks"])
    if not tasks:
        raise RuntimeError("seed Y requires selected tasks")
    plan = _read_json(PLAN_PATH)
    _configure_runner(plan)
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
    _configure_runner(plan)
    selection = _read_json(SELECTION)
    if not selection["selected_tasks"]:
        report = {
            "schema_version": 1,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "experiment_id": "ARC2_SCREEN_CONFIRM_SUPPORT_PANEL",
            "selection": selection,
            "decision": "inconclusive_no_seed_x_recoverable_oracle",
            "claim_boundary": (
                "Local screen/confirm panel only. No dev request."
            ),
        }
        _write_json(OUTPUT, report)
        return report
    run = _load_adaptive_run("y")
    truth, weights = _truth_and_weights()
    protected = protected_astra_keys(_read_json(DEFAULT_ASTRA_AUDIT))
    confirmation = evaluate_y_confirmation(
        run["attempts"],
        run["primary_ranked"],
        run["secondary_ranked"],
        truth,
        weights,
        selection["selected_tasks"],
        protected=protected,
    )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "experiment_id": "ARC2_SCREEN_CONFIRM_SUPPORT_PANEL",
        "plan_sha256": _sha256(PLAN_PATH),
        "panel_identity_sha256": _panel_identity_sha256(plan),
        "stress_identity_sha256": _stress_identity_sha256(),
        "source_audit_identity_sha256": (
            _source_audit_identity_sha256()
        ),
        "selection": selection,
        "confirmation": confirmation,
        "decision": confirmation["decision"],
        "claim_boundary": (
            "Seed X selected recoverable tasks and seed Y confirms the "
            "frozen rule. This local panel does not authorize dev."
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
            report = audit()
            print(json.dumps(report, indent=2))
            return
    if args.stage in ("y", "all"):
        print(json.dumps(run_y(args.y_minutes), indent=2))
    if args.stage in ("audit", "all"):
        report = audit()
        print(json.dumps(report, indent=2))
        print("wrote", OUTPUT)


if __name__ == "__main__":
    main()
