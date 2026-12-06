"""Audit a local TRM panel against the incumbent ARC2 submission."""

from __future__ import annotations

import argparse
import bz2
import json
import pickle
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _score(
    submission: dict[str, Any],
    solutions: dict[str, Any],
) -> tuple[float, dict[str, bool]]:
    solved = {}
    units = 0.0
    for task_id, answers in solutions.items():
        task_hits = 0
        for index, truth in enumerate(answers):
            row = submission[task_id][index]
            hit = any(
                np.array_equal(
                    np.asarray(row[name], dtype=int),
                    np.asarray(truth, dtype=int),
                )
                for name in ("attempt_1", "attempt_2")
            )
            solved[f"{task_id}_{index}"] = bool(hit)
            task_hits += int(hit)
        units += task_hits / len(answers)
    return 100.0 * units / len(solutions), solved


def _candidate_pool(
    root: Path,
    solutions: dict[str, Any],
) -> dict[str, list[np.ndarray]]:
    wanted = {
        f"{task_id}_{index}"
        for task_id, truths in solutions.items()
        for index in range(len(truths))
    }
    pool: dict[str, list[np.ndarray]] = {}
    if not root.is_dir():
        return pool
    for path in sorted(root.iterdir()):
        if not path.is_file() or path.name.endswith(".tmp"):
            continue
        key = path.name.split(".")[0]
        if not any(
            key == item or key.startswith(item + ".")
            for item in wanted
        ):
            continue
        try:
            with bz2.BZ2File(path, "rb") as handle:
                records = pickle.load(handle)
        except (OSError, EOFError, pickle.UnpicklingError):
            continue
        bucket = pool.setdefault(key, [])
        for record in records:
            if isinstance(record, dict) and "solution" in record:
                bucket.append(np.asarray(record["solution"], dtype=int))
    return pool


def _pool_evidence(
    pool: dict[str, list[np.ndarray]],
    solutions: dict[str, Any],
    trm: dict[str, Any],
) -> dict[str, Any]:
    exact = []
    trm_outside = []
    for task_id, truths in solutions.items():
        for index, truth in enumerate(truths):
            key = f"{task_id}_{index}"
            candidates = pool.get(key, [])
            target = np.asarray(truth, dtype=int)
            truth_in_pool = any(
                np.array_equal(candidate, target) for candidate in candidates
            )
            if truth_in_pool:
                exact.append(key)
            trm_grids = [
                np.asarray(trm[task_id][index][name], dtype=int)
                for name in ("attempt_1", "attempt_2")
            ]
            if any(
                np.array_equal(grid, target)
                and not any(
                    np.array_equal(grid, candidate) for candidate in candidates
                )
                for grid in trm_grids
            ):
                trm_outside.append(key)
    return {
        "candidate_count": sum(len(value) for value in pool.values()),
        "exact_outputs": sorted(exact),
        "trm_exact_truth_outside_pool": sorted(trm_outside),
    }


def _merge_policy(
    baseline: dict[str, Any],
    trm_early: dict[str, Any],
    trm_final: dict[str, Any],
    task_ids: list[str],
    policy: str,
) -> dict[str, Any]:
    result = json.loads(json.dumps(baseline))
    for task_id in task_ids:
        for index in range(len(result[task_id])):
            base = result[task_id][index]
            early = trm_early[task_id][index]["attempt_1"]
            final = trm_final[task_id][index]["attempt_1"]
            replacement = None
            if policy == "fill_duplicate":
                if base["attempt_1"] == base["attempt_2"] and final != base["attempt_1"]:
                    replacement = final
            elif policy == "checkpoint_agreement":
                if early == final and final != base["attempt_1"]:
                    replacement = final
            elif policy == "final_top1":
                if final != base["attempt_1"]:
                    replacement = final
            elif policy == "final_top2":
                if final != base["attempt_1"]:
                    replacement = final
                elif trm_final[task_id][index]["attempt_2"] != base["attempt_1"]:
                    replacement = trm_final[task_id][index]["attempt_2"]
            else:
                raise ValueError(f"unknown policy: {policy}")
            if replacement is not None and replacement not in (
                base["attempt_1"],
                base["attempt_2"],
            ):
                base["attempt_2"] = replacement
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--work-root",
        type=Path,
        default=ROOT / "research" / "trm_panel_20261101" / "run",
    )
    parser.add_argument(
        "--panel",
        type=Path,
        default=ROOT / "research" / "trm_panel_20261101" / "arc-agi_test_challenges.json",
    )
    parser.add_argument(
        "--baseline",
        type=Path,
        default=ROOT / "research" / "submission_local_astra.json",
    )
    parser.add_argument(
        "--solutions",
        type=Path,
        default=ROOT / "input" / "arc-agi_evaluation_solutions.json",
    )
    parser.add_argument(
        "--baseline-pool",
        type=Path,
        default=(
            ROOT
            / "kaggle_kernels"
            / "candidate_nvarc_adaptive"
            / "local_work"
            / "full_eval_passA"
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC2_TRM_PANEL_AUDIT_20261101.json",
    )
    args = parser.parse_args()

    panel = _load(args.panel)
    task_ids = sorted(panel)
    all_solutions = _load(args.solutions)
    solutions = {task_id: all_solutions[task_id] for task_id in task_ids}
    baseline = _load(args.baseline)
    early = _load(args.work_root / "trm_submission_early.json")
    final = _load(args.work_root / "trm_submission_final.json")

    if not (set(early) == set(final) == set(panel)):
        raise RuntimeError("TRM submissions do not match the selected panel")
    if not set(panel) <= set(baseline):
        raise RuntimeError("baseline is missing a panel task")

    base_score, base_solved = _score(baseline, solutions)
    trm_score, trm_solved = _score(final, solutions)
    baseline_pool = _candidate_pool(args.baseline_pool, solutions)
    baseline_pool_evidence = _pool_evidence(
        baseline_pool,
        solutions,
        final,
    )
    policies = {}
    for policy in (
        "fill_duplicate",
        "checkpoint_agreement",
        "final_top1",
        "final_top2",
    ):
        merged = _merge_policy(
            baseline,
            early,
            final,
            task_ids,
            policy,
        )
        score, solved = _score(merged, solutions)
        policies[policy] = {
            "score": score,
            "delta_vs_baseline": score - base_score,
            "gained": sorted(
                key for key, value in solved.items() if value and not base_solved[key]
            ),
            "lost": sorted(
                key for key, value in base_solved.items() if value and not solved[key]
            ),
            "attempt_1_unchanged": all(
                merged[task_id][index]["attempt_1"]
                == baseline[task_id][index]["attempt_1"]
                for task_id in task_ids
                for index in range(len(panel[task_id]["test"]))
            ),
        }

    report = {
        "schema_version": 1,
        "panel": str(args.panel.resolve().relative_to(ROOT)),
        "tasks": task_ids,
        "task_count": len(task_ids),
        "outputs": sum(len(solutions[task_id]) for task_id in task_ids),
        "baseline": {
            "score": base_score,
            "solved": sorted(key for key, value in base_solved.items() if value),
        },
        "trm": {
            "score": trm_score,
            "delta_vs_baseline": trm_score - base_score,
            "solved": sorted(key for key, value in trm_solved.items() if value),
            "gained_vs_baseline": sorted(
                key for key, value in trm_solved.items() if value and not base_solved[key]
            ),
            "lost_vs_baseline": sorted(
                key for key, value in base_solved.items() if value and not trm_solved[key]
            ),
        },
        "baseline_candidate_pool": baseline_pool_evidence,
        "policies": policies,
        "claim_boundary": (
            "Fixed local panel selected from outputs missed by the incumbent. "
            "Answers are used only for post-prediction scoring."
        ),
    }
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
