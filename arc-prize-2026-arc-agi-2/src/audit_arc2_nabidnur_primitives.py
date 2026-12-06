"""Audit the public Nabidnur symmetry/hole/path primitive branch."""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
TOOLKIT = ROOT / "research" / "public_refresh_20261101" / "nabidnur_toolkit"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(TOOLKIT))

from arc_agi_lib.primitives import (  # noqa: E402
    fit_hole_colors,
    hole_recolor_apply,
    path_propagation_fit,
    path_propagation_predict,
    symmetry_fill_apply,
    symmetry_fill_fit,
)
from audit_arc2_trm_panel import _candidate_pool  # noqa: E402


DEFAULT_OUTPUT = ROOT / "research" / "ARC2_NABIDNUR_PRIMITIVES_AUDIT_20261101.json"


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _grid_key(grid: Any) -> tuple[tuple[int, ...], ...]:
    return tuple(
        tuple(int(value) for value in row)
        for row in np.asarray(grid, dtype=int)
    )


def _verified_candidates(task: dict[str, Any], test_input: list[list[int]]) -> dict[str, list[list[int]]]:
    predictions: dict[str, list[list[int]]] = {}
    symmetry = symmetry_fill_fit(task)
    if symmetry is not None:
        predicted = symmetry_fill_apply(test_input, symmetry)
        if predicted is not None:
            predictions["symmetry_fill"] = predicted

    colors = fit_hole_colors(task["train"])
    if colors is not None:
        exact = True
        for pair in task["train"]:
            predicted = hole_recolor_apply(
                pair["input"],
                colors["hole"],
                colors["obj"],
                colors["outline"],
                colors["bg"],
            )
            if predicted != pair["output"]:
                exact = False
                break
        if exact:
            predictions["hole_recolor"] = hole_recolor_apply(
                test_input,
                colors["hole"],
                colors["obj"],
                colors["outline"],
                colors["bg"],
            )

    for direction in ("down", "up", "right", "left"):
        fitted = path_propagation_fit(task, direction=direction)
        if fitted is None:
            continue
        predicted = path_propagation_predict(
            test_input,
            direction=direction,
            seed_color=fitted["path"],
            path_color=fitted["path"],
            obstacle_color=fitted["obstacle"],
            bg=fitted["bg"],
        )
        if predicted is not None:
            predictions[f"path_{direction}"] = predicted
    groups: dict[tuple[tuple[int, ...], ...], dict[str, Any]] = {}
    for reason, grid in predictions.items():
        key = _grid_key(grid)
        group = groups.setdefault(key, {"grid": grid, "reasons": []})
        group["reasons"].append(reason)
    return groups


def _exact_any(row: dict[str, Any], truth: Any) -> bool:
    target = np.asarray(truth, dtype=int)
    return any(
        np.array_equal(np.asarray(row[name], dtype=int), target)
        for name in ("attempt_1", "attempt_2")
    )


def _score(submission: dict[str, Any], solutions: dict[str, Any]) -> tuple[float, set[str]]:
    units = 0.0
    solved = set()
    for task_id, truths in solutions.items():
        hits = 0
        for index, truth in enumerate(truths):
            if _exact_any(submission[task_id][index], truth):
                solved.add(f"{task_id}_{index}")
                hits += 1
        units += hits / len(truths)
    return 100.0 * units / len(solutions), solved


def main() -> None:
    challenges = _load(ROOT / "input" / "arc-agi_evaluation_challenges.json")
    solutions = _load(ROOT / "input" / "arc-agi_evaluation_solutions.json")
    baseline = _load(ROOT / "research" / "submission_local_astra.json")
    candidates: dict[str, dict[str, Any]] = {}
    for task_id, task in challenges.items():
        for index, test_case in enumerate(task["test"]):
            key = f"{task_id}_{index}"
            groups = _verified_candidates(task, test_case["input"])
            predicted = next(iter(groups.values())) if len(groups) == 1 else None
            candidates[key] = {
                "prediction_groups": len(groups),
                "prediction": predicted["grid"] if predicted else None,
                "reasons": predicted["reasons"] if predicted else [],
            }

    safe = deepcopy(baseline)
    aggressive = deepcopy(baseline)
    safe_activated = []
    aggressive_activated = []
    for key, item in candidates.items():
        if item["prediction"] is None:
            continue
        task_id, index_text = key.rsplit("_", 1)
        index = int(index_text)
        row = safe[task_id][index]
        prediction = item["prediction"]
        if (
            row["attempt_1"] == row["attempt_2"]
            or row["attempt_1"] == [[0]]
            or row["attempt_2"] == [[0]]
        ) and prediction not in (row["attempt_1"], row["attempt_2"]):
            row["attempt_2"] = prediction
            safe_activated.append(key)
        aggressive_row = aggressive[task_id][index]
        if prediction not in (
            aggressive_row["attempt_1"],
            aggressive_row["attempt_2"],
        ):
            aggressive_row["attempt_2"] = prediction
            aggressive_activated.append(key)

    base_score, base_solved = _score(baseline, solutions)
    safe_score, safe_solved = _score(safe, solutions)
    aggressive_score, aggressive_solved = _score(aggressive, solutions)
    pool = _candidate_pool(
        ROOT
        / "kaggle_kernels"
        / "candidate_nvarc_adaptive"
        / "local_work"
        / "full_eval_passA",
        solutions,
    )
    candidate_exact = []
    novel_exact = []
    for key, item in candidates.items():
        if item["prediction"] is None:
            continue
        task_id, index_text = key.rsplit("_", 1)
        truth = np.asarray(solutions[task_id][int(index_text)], dtype=int)
        if np.array_equal(np.asarray(item["prediction"], dtype=int), truth):
            candidate_exact.append(key)
            if not any(
                np.array_equal(candidate, truth)
                for candidate in pool.get(key, [])
            ):
                novel_exact.append(key)

    report = {
        "schema_version": 1,
        "source": str(TOOLKIT),
        "outputs": len(candidates),
        "unique_verified_predictions": sum(
            item["prediction"] is not None for item in candidates.values()
        ),
        "ambiguous_predictions": sum(
            item["prediction_groups"] > 1 for item in candidates.values()
        ),
        "exact_predictions": sorted(candidate_exact),
        "exact_outside_qwen_pool": sorted(novel_exact),
        "control": {"score": base_score, "solved": sorted(base_solved)},
        "safe_overlay": {
            "activated": sorted(safe_activated),
            "score": safe_score,
            "delta_points": safe_score - base_score,
            "gained": sorted(safe_solved - base_solved),
            "lost": sorted(base_solved - safe_solved),
        },
        "aggressive_overlay": {
            "activated": sorted(aggressive_activated),
            "score": aggressive_score,
            "delta_points": aggressive_score - base_score,
            "gained": sorted(aggressive_solved - base_solved),
            "lost": sorted(base_solved - aggressive_solved),
        },
        "candidates": candidates,
        "decision": (
            "advance_nabidnur_safe_primitives"
            if safe_score > base_score and not (base_solved - safe_solved)
            else "reject_nabidnur_primitives"
        ),
        "claim_boundary": (
            "Public evaluation replay with all primitive outputs required to "
            "reproduce every demonstration exactly and collapse to one unique "
            "prediction. Truth is used only after prediction."
        ),
    }
    DEFAULT_OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
