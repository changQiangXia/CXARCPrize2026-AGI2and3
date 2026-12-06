"""Audit the public 0.5 KGMon output-shape prior on cached ARC2 candidates."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"))

import arc_decoder as decoder  # noqa: E402
from arc2_test_matched_weights import build_test_matched_task_weights  # noqa: E402
from audit_arc2_cross_architecture_pool import (  # noqa: E402
    DEFAULT_ASTRA_AUDIT,
    DEFAULT_BASE_INFERENCE,
    DEFAULT_BASE_SUBMISSION,
    attempts_from_submission,
    protected_astra_keys,
)
from audit_nvarc_candidates import (  # noqa: E402
    grouped_candidates,
    load_candidates,
    score_outputs,
    task_fold,
    task_score_map,
)


OUTPUT = ROOT / "research" / "ARC2_SHAPE_PRIOR_AUDIT_20261101.json"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _key(grid: np.ndarray) -> tuple[tuple[int, ...], ...]:
    return tuple(tuple(int(value) for value in row) for row in np.asarray(grid))


def exact_shape_prior(
    task: dict,
    test_index: int,
) -> set[tuple[int, int]]:
    """Combine only strong, label-free shape relations from demonstrations."""
    test_shape = tuple(np.asarray(task["test"][test_index]["input"]).shape)
    inputs = [np.asarray(pair["input"]) for pair in task["train"]]
    outputs = [np.asarray(pair["output"]) for pair in task["train"]]
    prior = set()
    if any(inp.shape == out.shape for inp, out in zip(inputs, outputs)):
        prior.add(test_shape)
    output_shapes = {out.shape for out in outputs}
    if len(output_shapes) == 1:
        prior.add(next(iter(output_shapes)))
    ratios = {
        (
            round(out.shape[0] / inp.shape[0], 6),
            round(out.shape[1] / inp.shape[1], 6),
        )
        for inp, out in zip(inputs, outputs)
    }
    if len(ratios) == 1:
        ratio = next(iter(ratios))
        shape = (
            max(1, min(30, round(ratio[0] * test_shape[0]))),
            max(1, min(30, round(ratio[1] * test_shape[1]))),
        )
        prior.add(shape)
    return prior


def broad_demo_shape_prior(task: dict) -> set[tuple[int, int]]:
    return {
        tuple(np.asarray(pair["output"]).shape)
        for pair in task["train"]
    }


def _ranked(
    samples: dict[str, dict],
    previous: np.ndarray | None,
    prior: set[tuple[int, int]],
    *,
    bonus: float,
) -> list[np.ndarray]:
    groups = grouped_candidates(samples)
    scored = []
    for group in groups.values():
        grid = np.asarray(group.grid, dtype=int)
        shape = tuple(grid.shape)
        repeated_shape = (
            previous is not None
            and tuple(previous.shape) == shape
        )
        score = float(decoder.getter_kgmon(group.guesses))
        if shape in prior or repeated_shape:
            score += bonus
        scored.append((score, _key(grid), grid))
    scored.sort(key=lambda row: (-row[0], row[1]))
    return [row[2] for row in scored]


def _evaluate(
    selected: dict[str, tuple[np.ndarray, np.ndarray]],
    baseline: dict[str, tuple[np.ndarray, np.ndarray]],
    truth: dict[str, np.ndarray],
    weights: dict[str, float],
    tasks: list[str],
) -> dict:
    score, solved = score_outputs(
        {key: list(value) for key, value in selected.items()},
        truth,
        weights,
        len(tasks),
    )
    control_score, control_solved = score_outputs(
        {key: list(value) for key, value in baseline.items()},
        truth,
        weights,
        len(tasks),
    )
    changed = [
        key for key in selected
        if not np.array_equal(selected[key][1], baseline[key][1])
    ]
    task_selected = task_score_map(solved, weights)
    task_control = task_score_map(control_solved, weights)
    folds = []
    for fold in range(5):
        fold_tasks = [task for task in tasks if task_fold(task, 5) == fold]
        folds.append(
            100.0
            * float(
                np.mean(
                    [
                        task_selected.get(task, 0.0)
                        - task_control.get(task, 0.0)
                        for task in fold_tasks
                    ]
                )
            )
        )
    return {
        "score": score,
        "delta_points": score - control_score,
        "gained": sorted(solved - control_solved),
        "lost": sorted(control_solved - solved),
        "changed_outputs": len(changed),
        "attempt1_changes": sum(
            not np.array_equal(selected[key][0], baseline[key][0])
            for key in selected
        ),
        "fold_deltas": folds,
    }


def audit() -> dict:
    evaluation = _load(ROOT / "input" / "arc-agi_evaluation_challenges.json")
    test = _load(ROOT / "input" / "arc-agi_test_challenges.json")
    solutions = _load(ROOT / "input" / "arc-agi_evaluation_solutions.json")
    baseline = attempts_from_submission(_load(DEFAULT_BASE_SUBMISSION))
    protected = protected_astra_keys(_load(DEFAULT_ASTRA_AUDIT))
    samples = load_candidates(DEFAULT_BASE_INFERENCE, "base")
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    uniform = {
        key: 1.0 / len(solutions[key.rsplit("_", 1)[0]])
        for key in truth
    }
    task_weights, weight_manifest = build_test_matched_task_weights(
        evaluation,
        test,
    )
    matched = {
        f"{task}_{index}": task_weights[task] / len(grids)
        for task, grids in solutions.items()
        for index in range(len(grids))
    }
    policies = {"control": baseline}
    for prior_name, prior_fn in (
        ("exact", lambda task, index: exact_shape_prior(task, index)),
        ("broad_demo", lambda task, index: broad_demo_shape_prior(task)),
    ):
        full = {}
        attempt2 = {}
        for key, (attempt1, attempt2_grid) in baseline.items():
            task, raw_index = key.rsplit("_", 1)
            index = int(raw_index)
            prior = prior_fn(evaluation[task], index)
            ranked = _ranked(
                samples.get(key, {}),
                attempt1,
                prior,
                bonus=0.5,
            )
            if key in protected or not ranked:
                full[key] = (attempt1, attempt2_grid)
                attempt2[key] = (attempt1, attempt2_grid)
                continue
            second = next(
                (
                    grid for grid in ranked[1:]
                    if not np.array_equal(grid, ranked[0])
                ),
                ranked[0],
            )
            full[key] = (
                np.asarray(ranked[0], dtype=int),
                np.asarray(second, dtype=int),
            )
            alternative = next(
                (
                    grid for grid in ranked
                    if not np.array_equal(grid, attempt1)
                ),
                attempt2_grid,
            )
            attempt2[key] = (
                attempt1,
                np.asarray(alternative, dtype=int),
            )
        policies[f"{prior_name}_full"] = full
        policies[f"{prior_name}_attempt2"] = attempt2
    results = {
        weight_name: {
            name: _evaluate(selected, baseline, truth, weights, list(solutions))
            for name, selected in policies.items()
        }
        for weight_name, weights in (
            ("uniform", uniform),
            ("hidden_test_matched", matched),
        )
    }
    safe = []
    for name in policies:
        if name == "control":
            continue
        if all(
            not row["lost"] and row["delta_points"] > 0
            for row in (results["uniform"][name], results["hidden_test_matched"][name])
        ):
            safe.append(name)
    eligible = any(
        results["uniform"][name]["attempt1_changes"] == 0
        and len(results["uniform"][name]["gained"]) >= 1
        for name in safe
    )
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_SHAPE_PRIOR_AUDIT",
        "weights": weight_manifest,
        "results": results,
        "safe_candidates": safe,
        "decision": {
            "eligible_for_independent_confirmation": eligible,
            "status": (
                "held_for_confirmation"
                if eligible
                else "reject_or_shadow_only"
            ),
        },
        "claim_boundary": (
            "Cached public-evaluation replay. Shapes are derived from "
            "demonstrations and test inputs only; labels score frozen outputs."
        ),
    }


def main() -> None:
    report = audit()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    for weight_name, rows in report["results"].items():
        print(weight_name)
        for name, row in rows.items():
            print(
                f"  {name}: delta={row['delta_points']:+.3f} "
                f"gain={len(row['gained'])} loss={len(row['lost'])} "
                f"a1={row['attempt1_changes']} changed={row['changed_outputs']}"
            )
    print(report["decision"])


if __name__ == "__main__":
    main()
