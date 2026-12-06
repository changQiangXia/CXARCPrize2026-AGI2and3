"""Evaluate a completed local NVARC candidate with exact task weighting."""

from __future__ import annotations

import argparse
import json
import sys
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
sys.path.insert(0, str(LOCAL_WORK))

from arc_decoder import ArcDecoder  # noqa: E402
from arc_loader import ArcDataset  # noqa: E402


def score_results(
    results: dict[str, list[np.ndarray]],
    solutions: dict[str, list[list[list[int]]]],
) -> dict:
    task_units = 0.0
    solved_outputs = []
    task_scores = {}
    for task_id, expected_outputs in solutions.items():
        task_score = 0.0
        for index, expected in enumerate(expected_outputs):
            output_key = f"{task_id}_{index}"
            selected = results.get(output_key, [])
            if any(
                np.array_equal(candidate, np.asarray(expected))
                for candidate in selected[:2]
            ):
                weight = 1.0 / len(expected_outputs)
                task_units += weight
                task_score += weight
                solved_outputs.append(output_key)
        task_scores[task_id] = task_score
    return {
        "task_units": task_units,
        "percentage": 100.0 * task_units / len(solutions),
        "solved_outputs": sorted(solved_outputs),
        "solved_tasks": sum(score >= 1.0 for score in task_scores.values()),
        "partially_solved_tasks": sum(
            0.0 < score < 1.0 for score in task_scores.values()
        ),
        "task_scores": task_scores,
    }


def paired_task_bootstrap(
    primary_scores: dict[str, float],
    selected_scores: dict[str, float],
    iterations: int = 5000,
    seed: int = 20261022,
) -> dict:
    tasks = sorted(primary_scores)
    differences = np.asarray(
        [
            selected_scores[task] - primary_scores[task]
            for task in tasks
        ],
        dtype=float,
    )
    rng = np.random.default_rng(seed)
    indices = rng.integers(
        0,
        len(tasks),
        size=(iterations, len(tasks)),
    )
    bootstrap_points = 100.0 * differences[indices].mean(axis=1)
    return {
        "delta_points": 100.0 * float(differences.mean()),
        "delta_task_units": float(differences.sum()),
        "bootstrap_95_ci_points": [
            float(np.quantile(bootstrap_points, 0.025)),
            float(np.quantile(bootstrap_points, 0.975)),
        ],
        "probability_delta_positive": float(
            np.mean(bootstrap_points > 0)
        ),
        "tasks_gained": int(np.sum(differences > 0)),
        "tasks_lost": int(np.sum(differences < 0)),
        "bootstrap_iterations": iterations,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, default=ROOT / "input")
    parser.add_argument("--inference-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--quantile", type=float, default=0.4)
    args = parser.parse_args()

    challenges = json.loads(
        (args.input_dir / "arc-agi_evaluation_challenges.json").read_text()
    )
    solutions = json.loads(
        (args.input_dir / "arc-agi_evaluation_solutions.json").read_text()
    )
    data = ArcDataset.from_file(
        args.input_dir / "arc-agi_evaluation_challenges.json"
    ).load_replies(args.input_dir / "arc-agi_evaluation_solutions.json")
    decoder = ArcDecoder(data.split_multi_replies(), n_guesses=2)
    decoder.load_decoded_results(str(args.inference_dir))

    primary, secondary = decoder.split_passes(decoder.decoded_results)
    primary_decoder = ArcDecoder(None, 2)
    primary_decoder.decoded_results = primary
    primary_results = primary_decoder.run_selection_algo()
    selected_results = decoder.run_rank_fusion_selection_algo(
        quantile=args.quantile
    )
    submission = data.get_submission(selected_results)
    fallback_keys = data.complete_submission_with_fallback(
        selected_results,
        submission,
    )
    data.assert_submission_complete(submission)
    truth = {
        f"{task_id}_{index}": np.asarray(expected)
        for task_id, outputs in solutions.items()
        for index, expected in enumerate(outputs)
    }
    fallback_details = []
    for key in fallback_keys:
        base_id, index_text = key.rsplit("_", 1)
        output = submission[base_id][int(index_text)]
        fallback_details.append(
            {
                "output_key": key,
                "correct": any(
                    np.array_equal(
                        np.asarray(output[attempt]),
                        truth[key],
                    )
                    for attempt in ("attempt_1", "attempt_2")
                ),
            }
        )

    primary_score = score_results(primary_results, solutions)
    selected_score = score_results(selected_results, solutions)
    paired = paired_task_bootstrap(
        primary_score["task_scores"],
        selected_score["task_scores"],
    )
    validated_units = data.validate_submission(submission)
    fallback_units = sum(
        1.0 / len(solutions[key.rsplit("_", 1)[0]])
        for key in fallback_keys
        if any(
            np.array_equal(
                np.asarray(
                    submission[key.rsplit("_", 1)[0]]
                    [int(key.rsplit("_", 1)[1])]
                    [attempt]
                ),
                truth[key],
            )
            for attempt in ("attempt_1", "attempt_2")
        )
    )
    if not np.isclose(
        validated_units,
        selected_score["task_units"] + fallback_units,
    ):
        raise RuntimeError(
            "Manual and ArcDataset scores disagree: "
            f"{selected_score['task_units'] + fallback_units} != "
            f"{validated_units}"
        )

    quantile_rows = []
    for quantile in (
        0.3,
        0.35,
        0.4,
        0.45,
        0.5,
        0.55,
        0.6,
        0.65,
        0.7,
        0.75,
        0.8,
        1.0,
    ):
        result = decoder.run_rank_fusion_selection_algo(
            quantile=quantile
        )
        row = score_results(result, solutions)
        row["quantile"] = quantile
        row.pop("task_scores")
        quantile_rows.append(row)

    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "inference_dir": str(args.inference_dir.resolve()),
        "task_count": len(challenges),
        "test_output_count": sum(
            len(task["test"]) for task in challenges.values()
        ),
        "candidate_coverage": {
            "primary_outputs": len(primary),
            "secondary_outputs": len(secondary),
            "selected_outputs": len(selected_results),
            "fallback_outputs": len(fallback_keys),
            "fallback_keys": fallback_keys,
            "fallback_correct_outputs": sum(
                row["correct"] for row in fallback_details
            ),
            "fallback_details": fallback_details,
        },
        "primary": primary_score,
        "selected": selected_score,
        "selected_fraction": args.quantile,
        "delta_task_units_vs_primary": (
            selected_score["task_units"]
            - primary_score["task_units"]
        ),
        "paired_bootstrap_vs_primary": paired,
        "outputs_gained_vs_primary": sorted(
            set(selected_score["solved_outputs"])
            - set(primary_score["solved_outputs"])
        ),
        "outputs_lost_vs_primary": sorted(
            set(primary_score["solved_outputs"])
            - set(selected_score["solved_outputs"])
        ),
        "validated_task_units": validated_units,
        "validated_percentage": 100.0 * validated_units / len(challenges),
        "fallback_task_units": fallback_units,
        "quantile_sensitivity": quantile_rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(
        f"primary={primary_score['percentage']:.3f}% "
        f"selected={selected_score['percentage']:.3f}% "
        f"delta={report['delta_task_units_vs_primary']:+.3f} "
        f"gained={len(report['outputs_gained_vs_primary'])} "
        f"lost={len(report['outputs_lost_vs_primary'])} "
        f"fallbacks={len(fallback_keys)}"
    )
    print("wrote", args.output)


if __name__ == "__main__":
    main()
