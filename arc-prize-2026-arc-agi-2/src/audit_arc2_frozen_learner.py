"""Evaluate the public K2 frozen learner as an independent ARC2 view ensemble."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LEARNER_ROOT = ROOT / "research" / "public_refresh_20261101" / "frozen_learner_data"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(LEARNER_ROOT))

from audit_arc2_trm_panel import _candidate_pool  # noqa: E402
from flywheel.batches import query_arrays  # noqa: E402
from flywheel.tasks import crop, task_from_json  # noqa: E402
from flywheel.views import task_view, unsee, views  # noqa: E402

import learner  # noqa: E402


DEFAULT_OUTPUT = ROOT / "research" / "ARC2_FROZEN_LEARNER_AUDIT_20261101.json"
DEFAULT_BASELINE = ROOT / "research" / "submission_local_astra.json"


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _grid_key(grid: np.ndarray) -> tuple[tuple[int, ...], ...]:
    return tuple(
        tuple(int(value) for value in row)
        for row in np.asarray(grid, dtype=int)
    )


def _load_tasks(challenges: dict[str, Any], task_ids: list[str], side: int):
    tasks = []
    for task_id in task_ids:
        raw = deepcopy(challenges[task_id])
        for pair in raw["test"]:
            pair["output"] = pair["input"]
        tasks.append(task_from_json(task_id, raw))
    return tasks


def _predict_tasks(model: Any, tasks: list[Any], side: int) -> dict[str, Any]:
    per_task: dict[str, list[list[np.ndarray]]] = defaultdict(list)
    for task in tasks:
        vote_groups: list[dict[tuple, list[np.ndarray]]] = [
            {} for _ in task.test
        ]
        view_list = views(4, np.random.default_rng(0))
        for view in view_list:
            transformed = task_view(task, view)
            inputs, outputs, n_pairs, keys = query_arrays([transformed], side)
            canvases = learner.predict(model, inputs, outputs, n_pairs)
            for (_, test_index), canvas in zip(keys, canvases, strict=True):
                grid = crop(canvas)
                if grid is None:
                    continue
                original = unsee(grid, view)
                key = (original.shape, original.tobytes())
                vote_groups[test_index].setdefault(key, []).append(original)
        ranked = []
        for groups in vote_groups:
            ordered = sorted(
                groups.values(),
                key=len,
                reverse=True,
            )
            ranked.append(
                {
                    "attempts": [group[0] for group in ordered[:2]],
                    "votes": [len(group) for group in ordered[:2]],
                    "unique": len(ordered),
                }
            )
        per_task[task.id] = ranked
    return per_task


def _exact_any(row: dict[str, Any], truth: Any) -> bool:
    target = np.asarray(truth, dtype=int)
    return any(
        np.array_equal(np.asarray(row[name], dtype=int), target)
        for name in ("attempt_1", "attempt_2")
    )


def _task_score(submission: dict[str, Any], solutions: dict[str, Any]) -> tuple[float, set[str]]:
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


def _frozen_submission(prediction: dict[str, Any], task_ids: list[str]) -> dict[str, Any]:
    submission = {}
    for task_id in task_ids:
        rows = prediction[task_id]
        converted = []
        for item in rows:
            attempts = item["attempts"] or [np.asarray([[0]], dtype=int)]
            first = attempts[0].astype(int).tolist()
            second = (
                attempts[1].astype(int).tolist()
                if len(attempts) > 1
                else first
            )
            converted.append(
                {"attempt_1": first, "attempt_2": second}
            )
        submission[task_id] = converted
    return submission


def _safe_fill(
    baseline: dict[str, Any],
    frozen: dict[str, Any],
    task_ids: list[str],
) -> tuple[dict[str, Any], list[str]]:
    merged = deepcopy(baseline)
    activated = []
    placeholder = [[0]]
    for task_id in task_ids:
        for index in range(len(merged[task_id])):
            row = merged[task_id][index]
            eligible = (
                row["attempt_1"] == row["attempt_2"]
                or row["attempt_1"] == placeholder
                or row["attempt_2"] == placeholder
            )
            if not eligible:
                continue
            candidate = frozen[task_id][index]["attempt_1"]
            if candidate in (row["attempt_1"], row["attempt_2"]):
                continue
            row["attempt_2"] = candidate
            activated.append(f"{task_id}_{index}")
    return merged, activated


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", default=None)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--submission-output",
        type=Path,
        default=ROOT / "research" / "ARC2_FROZEN_LEARNER_SUBMISSION_20261101.json",
    )
    parser.add_argument(
        "--pool-root",
        type=Path,
        default=(
            ROOT
            / "kaggle_kernels"
            / "candidate_nvarc_adaptive"
            / "local_work"
            / "full_eval_passA"
        ),
    )
    args = parser.parse_args()

    challenges = _load(ROOT / "input" / "arc-agi_evaluation_challenges.json")
    solutions = _load(ROOT / "input" / "arc-agi_evaluation_solutions.json")
    task_ids = (
        [item.strip() for item in args.tasks.split(",") if item.strip()]
        if args.tasks
        else list(challenges)
    )
    missing = [task_id for task_id in task_ids if task_id not in challenges]
    if missing:
        raise SystemExit(f"unknown tasks: {missing}")

    config = _load(LEARNER_ROOT / "config.json")
    model = learner.load(str(LEARNER_ROOT), args.device)
    started = time.time()
    prediction = _predict_tasks(model, _load_tasks(challenges, task_ids, config["side"]), config["side"])
    elapsed = time.time() - started
    frozen = _frozen_submission(prediction, task_ids)
    baseline_all = _load(args.baseline)
    baseline = {task_id: baseline_all[task_id] for task_id in task_ids}
    subset_solutions = {task_id: solutions[task_id] for task_id in task_ids}
    frozen_score, frozen_solved = _task_score(frozen, subset_solutions)
    base_score, base_solved = _task_score(baseline, subset_solutions)
    merged, activated = _safe_fill(baseline, frozen, task_ids)
    merged_score, merged_solved = _task_score(merged, subset_solutions)

    pool = _candidate_pool(args.pool_root, subset_solutions)
    novel_generation = []
    frozen_exact = []
    for task_id, truths in subset_solutions.items():
        for index, truth in enumerate(truths):
            key = f"{task_id}_{index}"
            target = np.asarray(truth, dtype=int)
            row = frozen[task_id][index]
            exact = _exact_any(row, target)
            if not exact:
                continue
            frozen_exact.append(key)
            if not any(
                np.array_equal(candidate, target)
                for candidate in pool.get(key, [])
            ):
                novel_generation.append(key)

    report = {
        "schema_version": 1,
        "method": "K2 static in-context learner, 8 D4 x 4 colour views",
        "tasks": task_ids,
        "outputs": sum(len(solutions[task_id]) for task_id in task_ids),
        "elapsed_seconds": elapsed,
        "device": args.device,
        "model_sha256": "03b3344ff6c1f54b0d2df9932789ead4824b6e89a6f307d02d77e1276fb33330",
        "control": {
            "score": base_score,
            "solved": sorted(base_solved),
        },
        "frozen_alone": {
            "score": frozen_score,
            "delta_vs_control": frozen_score - base_score,
            "solved": sorted(frozen_solved),
            "exact_outputs": sorted(frozen_exact),
            "exact_truth_outside_qwen_pool": sorted(novel_generation),
        },
        "safe_duplicate_or_placeholder_fill": {
            "score": merged_score,
            "delta_vs_control": merged_score - base_score,
            "activated": activated,
            "gained": sorted(merged_solved - base_solved),
            "lost": sorted(base_solved - merged_solved),
            "attempt_1_unchanged": all(
                merged[task_id][index]["attempt_1"]
                == baseline[task_id][index]["attempt_1"]
                for task_id in task_ids
                for index in range(len(baseline[task_id]))
            ),
        },
        "prediction_details": {
            task_id: [
                {
                    "votes": item["votes"],
                    "unique": item["unique"],
                    "shapes": [
                        list(grid.shape) for grid in item["attempts"]
                    ],
                }
                for item in rows
            ]
            for task_id, rows in prediction.items()
        },
        "decision": (
            "advance_frozen_learner_fill"
            if merged_score > base_score
            and merged_solved >= base_solved
            else "reject_frozen_learner_fill"
        ),
        "claim_boundary": (
            "Public-evaluation replay. Predictions use demonstrations and test "
            "inputs only; answers are opened only for post-prediction scoring."
        ),
    }
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.submission_output.write_text(
        json.dumps(frozen, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
