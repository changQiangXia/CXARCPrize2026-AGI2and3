"""Audit the deployable transformed A+B plus cross-seed pixel overlay."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PANEL_ROOT = Path(
    os.getenv(
        "ARCX_PANEL_ROOT",
        str(ROOT / "research" / "transformed_support_panel"),
    )
)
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

from audit_arc2_cross_architecture_pool import (  # noqa: E402
    paired_bootstrap,
    score_outputs,
)
from audit_arc2_pixel_consensus import (  # noqa: E402
    pixel_consensus,
    pixel_supermajority,
)

DEFAULT_OUTPUT = Path(
    os.getenv(
        "ARCX_OVERLAY_OUTPUT",
        str(
            ROOT
            / "research"
            / "ARC2_TRANSFORMED_DEPLOYABLE_OVERLAY_20261031.json"
        ),
    )
)


def _load_run(seed_name: str):
    from arc_decoder import ArcDecoder, score_kgmon
    from arc_loader import ArcDataset

    challenge_path = (
        PANEL_ROOT
        / "input"
        / "arc-agi_evaluation_challenges.json"
    )
    solution_path = (
        PANEL_ROOT
        / "input"
        / "arc-agi_evaluation_solutions.json"
    )
    data = ArcDataset.from_file(challenge_path).load_replies(
        solution_path
    )
    decoder = ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(
        str(PANEL_ROOT / f"run_{seed_name}" / "inference_outputs")
    )
    primary, secondary = decoder.split_passes(
        decoder.decoded_results
    )
    rank_fused = decoder.run_rank_fusion_selection_algo()
    submission = data.get_submission(rank_fused)
    data.complete_submission_with_fallback(rank_fused, submission)
    data.assert_submission_complete(submission)
    return {
        "data": data,
        "decoder": decoder,
        "primary": primary,
        "secondary": secondary,
        "primary_ranked": {
            key: [np.asarray(grid) for grid in score_kgmon(samples)]
            for key, samples in primary.items()
        },
        "secondary_ranked": {
            key: [np.asarray(grid) for grid in score_kgmon(samples)]
            for key, samples in secondary.items()
        },
        "submission": submission,
    }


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


def audit() -> dict:
    challenges = json.loads(
        (
            PANEL_ROOT
            / "input"
            / "arc-agi_evaluation_challenges.json"
        ).read_text(encoding="utf-8")
    )
    solutions = json.loads(
        (
            PANEL_ROOT
            / "input"
            / "arc-agi_evaluation_solutions.json"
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
    run_x = _load_run("x")
    run_y = _load_run("y")
    control = _attempts(run_x["submission"])
    baseline_score, baseline_solved = score_outputs(
        {key: list(value) for key, value in control.items()},
        truth,
        weights,
        task_count,
    )

    pools = (
        run_x["primary_ranked"],
        run_x["secondary_ranked"],
        run_y["primary_ranked"],
        run_y["secondary_ranked"],
    )
    oracle_outputs = []
    for key in truth:
        if any(
            key in pool
            and any(np.array_equal(grid, truth[key]) for grid in pool[key])
            for pool in pools
        ):
            oracle_outputs.append(key)
    recoverable = sorted(set(oracle_outputs) - baseline_solved)

    def evaluate_rule(name: str, rule) -> dict:
        selected = {}
        changes = []
        for key, (attempt1, attempt2) in control.items():
            candidates = []
            for pool in pools:
                candidates.extend(pool.get(key, [])[:2])
            replacement = rule(candidates, attempt2)
            if (
                np.array_equal(replacement, attempt1)
                or np.array_equal(replacement, attempt2)
            ):
                selected[key] = (attempt1, attempt2)
                continue
            selected[key] = (attempt1, replacement)
            changes.append(
                {
                    "output_key": key,
                    "replacement_correct": bool(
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
        score, solved = score_outputs(
            {key: list(value) for key, value in selected.items()},
            truth,
            weights,
            task_count,
        )
        gained = sorted(solved - baseline_solved)
        lost = sorted(baseline_solved - solved)
        return {
            "name": name,
            "score": score,
            "delta_points": score - baseline_score,
            "gained": gained,
            "lost": lost,
            "changed_outputs": len(changes),
            "correct_replacements": sum(
                row["replacement_correct"] for row in changes
            ),
            "replacement_precision": (
                sum(row["replacement_correct"] for row in changes)
                / len(changes)
                if changes
                else 0.0
            ),
            "changes": changes,
            "bootstrap": paired_bootstrap(
                solved,
                baseline_solved,
                weights,
                task_count,
                iterations=20_000,
            ),
        }

    simple = evaluate_rule(
        "simple_majority",
        lambda candidates, attempt2: pixel_consensus(
            candidates,
            attempt2,
            include_attempt2=False,
            weighted=False,
        ),
    )
    supermajority = evaluate_rule(
        "three_of_four",
        lambda candidates, attempt2: pixel_supermajority(
            candidates,
            attempt2,
            required_votes=3,
        ),
    )
    checks = {
        "control_complete": set(control) == set(truth),
        "oracle_present": bool(oracle_outputs),
        "recoverable_oracle_present": bool(recoverable),
        "simple_no_output_loss": not simple["lost"],
        "simple_at_least_one_gain": bool(simple["gained"]),
        "supermajority_no_output_loss": not supermajority["lost"],
        "supermajority_at_least_one_gain": bool(
            supermajority["gained"]
        ),
    }
    if not recoverable:
        decision = "inconclusive_no_recoverable_oracle"
    elif (
        not simple["lost"]
        and simple["gained"]
        or not supermajority["lost"]
        and supermajority["gained"]
    ):
        decision = "advance_to_larger_independent_panel"
    else:
        decision = "kill"
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_TRANSFORMED_DEPLOYABLE_OVERLAY",
        "outputs": len(truth),
        "control": {
            "score": baseline_score,
            "solved": sorted(baseline_solved),
        },
        "oracle": {
            "outputs": sorted(oracle_outputs),
            "recoverable": recoverable,
        },
        "simple_majority": simple,
        "supermajority": supermajority,
        "checks": checks,
        "decision": decision,
        "claim_boundary": (
            "Four-output targeted transformed mechanism panel. No dev or "
            "hidden-score claim."
        ),
    }


def main() -> None:
    report = audit()
    DEFAULT_OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    print("wrote", DEFAULT_OUTPUT)


if __name__ == "__main__":
    main()
