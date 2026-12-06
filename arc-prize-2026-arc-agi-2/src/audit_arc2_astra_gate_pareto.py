"""Enumerate Astra candidates before the conservative confidence gate."""

from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "local_work"
)
if str(LOCAL_WORK) not in sys.path:
    sys.path.insert(0, str(LOCAL_WORK))

from candidate_solver import Abstain, fit, predict_candidates, reconstruct
from astra_bridge import structural_colors
from arc2_d4_tools import validate_grid


DEFAULT_BASELINES = (
    ROOT / "research" / "vendor" / "nvarc-harness" / "runs" / "s0"
    / "eval_submission_seed0.json",
    ROOT / "research" / "vendor" / "nvarc-harness" / "runs" / "s1"
    / "eval_submission_seed1.json",
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC2_ASTRA_GATE_PARETO_20261030.json"


def _candidate(
    train: list[dict[str, Any]],
    test_input: list[list[int]],
) -> tuple[list[list[int]] | None, dict[str, Any]]:
    """Rebuild expert_guess without its post-reconstruction confidence gate."""

    colors = structural_colors(train, test_input)
    if not colors:
        return None, {"reason": "shape/mask prefilter"}
    try:
        for index, pair in enumerate(train):
            others = train[:index] + train[index + 1 :]
            if pair["output"] not in predict_candidates(others, pair["input"]):
                return None, {"reason": f"LOO fold {index} mismatch"}
        models = fit(train)
        if len(models) != 1:
            return None, {"reason": "multiple fitted models"}
        color, label = models[0]
        if color not in colors:
            return None, {"reason": "mask prefilter contradicts fit"}
        _, info = reconstruct(test_input, color)
        predicted = predict_candidates(train, test_input)
        if len(predicted) != 1:
            return None, {"reason": "multiple outputs"}
        grid = predicted[0]
        validate_grid(grid)
        return grid, {
            "color": color,
            "orientation": label,
            "best": int(info["best_context_known_cells"]),
            "runner_up": int(info["runner_up_known_cells"]),
            "mask_area": int(info["mask_area"]),
        }
    except Exception as exc:
        return None, {"reason": f"{type(exc).__name__}: {exc}"[:200]}


def _score(
    submission: dict[str, Any],
    solutions: dict[str, Any],
) -> float:
    units = 0.0
    for task_id, expected_outputs in solutions.items():
        weight = 1.0 / len(expected_outputs)
        for index, expected in enumerate(expected_outputs):
            output = submission[task_id][index]
            if any(
                np.array_equal(np.asarray(output[name]), np.asarray(expected))
                for name in ("attempt_1", "attempt_2")
            ):
                units += weight
    return units


def _promoted(
    baseline: dict[str, Any],
    candidates: dict[str, dict[str, Any] | None],
    *,
    min_best: int,
    mask_factor: int,
    runner_factor: int,
) -> tuple[dict[str, Any], list[str]]:
    result = copy.deepcopy(baseline)
    promoted = []
    for key, candidate in candidates.items():
        if candidate is None:
            continue
        info = candidate["info"]
        if (
            info["best"] < min_best
            or info["best"] < mask_factor * info["mask_area"]
            or info["best"] < runner_factor * max(1, info["runner_up"])
        ):
            continue
        task_id, index_text = key.rsplit(":", 1)
        index = int(index_text)
        grid = candidate["grid"]
        current = result[task_id][index]
        if grid in (current["attempt_1"], current["attempt_2"]):
            continue
        result[task_id][index]["attempt_2"] = grid
        promoted.append(key)
    return result, promoted


def audit(
    input_dir: Path,
    baselines: list[Path],
    output: Path,
) -> dict[str, Any]:
    challenges = json.loads(
        (input_dir / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    solutions = json.loads(
        (input_dir / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    candidates = {}
    abstains = {}
    for task_id, task in challenges.items():
        for index, query in enumerate(task["test"]):
            key = f"{task_id}:{index}"
            grid, info = _candidate(task["train"], query["input"])
            if grid is None:
                abstains[key] = info
            else:
                candidates[key] = {"grid": grid, "info": info}
    baselines_payload = [
        json.loads(path.read_text(encoding="utf-8")) for path in baselines
    ]
    gate_results = []
    for min_best in (0, 10, 20, 30, 40, 50, 75, 100):
        for mask_factor in (0, 1, 2, 3):
            for runner_factor in (0, 2, 3, 4):
                deltas = []
                promoted_counts = []
                for baseline in baselines_payload:
                    before = _score(baseline, solutions)
                    after_submission, promoted = _promoted(
                        baseline,
                        candidates,
                        min_best=min_best,
                        mask_factor=mask_factor,
                        runner_factor=runner_factor,
                    )
                    after = _score(after_submission, solutions)
                    deltas.append(after - before)
                    promoted_counts.append(len(promoted))
                gate_results.append(
                    {
                        "min_best": min_best,
                        "mask_factor": mask_factor,
                        "runner_factor": runner_factor,
                        "mean_delta_task_units": float(np.mean(deltas)),
                        "min_delta_task_units": float(np.min(deltas)),
                        "promoted_counts": promoted_counts,
                    }
                )
    baseline_candidate = {
        "min_best": 50,
        "mask_factor": 3,
        "runner_factor": 4,
    }
    current = next(
        row
        for row in gate_results
        if all(row[key] == value for key, value in baseline_candidate.items())
    )
    zero_loss = [
        row
        for row in gate_results
        if row["min_delta_task_units"] >= 0
        and row["mean_delta_task_units"] > 0
    ]
    zero_loss.sort(
        key=lambda row: (
            -row["mean_delta_task_units"],
            row["min_best"],
            row["mask_factor"],
            row["runner_factor"],
        )
    )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input_dir": str(input_dir.resolve()),
        "baselines": [str(path.resolve()) for path in baselines],
        "candidate_count": len(candidates),
        "candidates": candidates,
        "abstain_count": len(abstains),
        "abstains": abstains,
        "current_gate": baseline_candidate,
        "current_gate_result": current,
        "zero_loss_positive_gates": zero_loss[:20],
        "all_gate_results": gate_results,
        "claim_boundary": (
            "Public-evaluation paired audit. Gate curves are diagnostic; "
            "they do not authorize changing the candidate or submitting."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, default=ROOT / "input")
    parser.add_argument(
        "--baselines",
        type=Path,
        nargs="+",
        default=list(DEFAULT_BASELINES),
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(args.input_dir, args.baselines, args.output)
    print(
        json.dumps(
            {
                "candidate_count": report["candidate_count"],
                "abstain_count": report["abstain_count"],
                "current_gate": report["current_gate_result"],
                "zero_loss_positive_gates": report[
                    "zero_loss_positive_gates"
                ][:10],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
