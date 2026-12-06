"""Audit exact-candidate projection of the frozen ARC2 pixel consensus.

CPU-only. This script never calls Kaggle, pushes a kernel, uploads a dataset,
trains a model, or submits to the competition.
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from src.arc2_consensus_projection_selector import (  # noqa: E402
    project_consensus_to_candidate,
)
from src.audit_arc2_metric_consensus import (  # noqa: E402
    _decoder_module,
    _score,
    _summary,
    _truth,
)
from src.audit_arc2_cross_architecture_pool import (  # noqa: E402
    DEFAULT_ASTRA_AUDIT,
    DEFAULT_BASE_SUBMISSION,
    attempts_from_submission,
    protected_astra_keys,
    output_weights,
    task_fold,
    task_score_map,
)


DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_CONSENSUS_PROJECTION_20261101.json"
)
PUBLIC_INPUT = ROOT / "input"
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _ranked(module, samples) -> list[np.ndarray]:
    if not samples:
        return []
    return [
        np.asarray(grid)
        for _, grid in module.ranked_kgmon(samples)
    ]


def _select_projection(
    *,
    module,
    control: dict,
    decoded_results: dict,
    protected: frozenset[str] = frozenset(),
) -> tuple[dict, dict]:
    primary, secondary = module.ArcDecoder.split_passes(decoded_results)
    treated = copy.deepcopy(control)
    diagnostics = {}
    for output_key, (attempt1, attempt2) in attempts_from_submission(
        control
    ).items():
        task, index_text = output_key.rsplit("_", 1)
        index = int(index_text)
        if output_key in protected:
            diagnostics[output_key] = {
                "protected": True,
                "selected": False,
            }
            continue
        selected, details = project_consensus_to_candidate(
            pass_a=_ranked(module, primary.get(output_key)),
            pass_b=_ranked(module, secondary.get(output_key)),
            attempt1=attempt1,
            attempt2=attempt2,
        )
        details["selected_changed_attempt2"] = details["selected"]
        diagnostics[output_key] = details
        if details["selected"]:
            treated[task][index]["attempt_1"] = attempt1.tolist()
            treated[task][index]["attempt_2"] = selected.tolist()
    return treated, diagnostics


def _panel(
    *,
    module,
    input_dir: Path,
    inference_dir: Path,
    base_submission: Path | None = None,
    protected: frozenset[str] = frozenset(),
) -> dict:
    challenges_path = input_dir / "arc-agi_evaluation_challenges.json"
    solutions_path = input_dir / "arc-agi_evaluation_solutions.json"
    from arc_loader import ArcDataset  # noqa: PLC0415

    data = ArcDataset.from_file(challenges_path).load_replies(
        solutions_path
    )
    decoder = module.ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(inference_dir))
    if base_submission is None:
        control = data.get_submission(decoder.run_selection_algo())
    else:
        control = _read_json(base_submission)
    treated, diagnostics = _select_projection(
        module=module,
        control=control,
        decoded_results=decoder.decoded_results,
        protected=protected,
    )
    solutions = _read_json(solutions_path)
    truth = _truth(solutions)
    weights = output_weights(solutions)
    summary = _summary(
        control,
        treated,
        truth,
        weights,
        len(solutions),
        diagnostics,
    )
    control_score, control_solved = _score(
        control,
        truth,
        weights,
        len(solutions),
    )
    treatment_score, treated_solved = _score(
        treated,
        truth,
        weights,
        len(solutions),
    )
    control_tasks = task_score_map(control_solved, weights)
    treated_tasks = task_score_map(treated_solved, weights)
    fold_deltas = []
    for fold in range(5):
        fold_tasks = [
            task for task in solutions if task_fold(task, 5) == fold
        ]
        differences = [
            treated_tasks.get(task, 0.0)
            - control_tasks.get(task, 0.0)
            for task in fold_tasks
        ]
        fold_deltas.append(
            {
                "fold": fold,
                "tasks": len(fold_tasks),
                "delta_points": (
                    100.0 * float(np.mean(differences))
                    if differences
                    else None
                ),
            }
        )
    summary["fold_deltas"] = fold_deltas
    return summary


def audit() -> dict:
    module = _decoder_module()
    public = _panel(
        module=module,
        input_dir=PUBLIC_INPUT,
        inference_dir=LOCAL_WORK / "full_eval_passA",
        base_submission=DEFAULT_BASE_SUBMISSION,
        protected=protected_astra_keys(_read_json(DEFAULT_ASTRA_AUDIT)),
    )

    targeted_root = ROOT / "research" / "targeted_support_panel"
    targeted = {
        "seed_x": _panel(
            module=module,
            input_dir=targeted_root / "input",
            inference_dir=targeted_root / "run_x" / "inference_outputs",
        ),
        "seed_y": _panel(
            module=module,
            input_dir=targeted_root / "input",
            inference_dir=targeted_root / "run_y" / "inference_outputs",
        ),
    }

    stress_root = ROOT / "research" / "woguoat_pixel_stress_panel"
    stress = {
        "seed1": _panel(
            module=module,
            input_dir=stress_root / "input",
            inference_dir=stress_root / "inference_outputs",
        ),
        "seed2": _panel(
            module=module,
            input_dir=stress_root / "input",
            inference_dir=(
                ROOT
                / "research"
                / "woguoat_pixel_stress_seed2"
                / "inference_outputs"
            ),
        ),
        "seed3": _panel(
            module=module,
            input_dir=stress_root / "input",
            inference_dir=(
                ROOT
                / "research"
                / "woguoat_lowrank_seed3"
                / "inference_outputs"
            ),
        ),
    }
    checks = {
        "public_positive": public["delta_points"] > 0,
        "public_zero_losses": not public["lost"],
        "targeted_zero_losses": all(
            not row["lost"] for row in targeted.values()
        ),
        "targeted_independent_gain": all(
            row["gained"] for row in targeted.values()
        ),
        "stress_zero_losses": all(
            not row["lost"] for row in stress.values()
        ),
        "stress_at_least_one_gain": any(
            row["gained"] for row in stress.values()
        ),
    }
    return {
        "schema_version": 1,
        "created_at": "2026-11-01T05:30:00+08:00",
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_CONSENSUS_PROJECTION",
        "rule": (
            "Compute the frozen three-of-four top-two pixel consensus; replace "
            "attempt_2 only with the nearest exact candidate from the union of "
            "A/B top-four candidates matching the incumbent shape."
        ),
        "public": public,
        "targeted": targeted,
        "stress": stress,
        "checks": checks,
        "decision": (
            "advance_component_no_dev"
            if all(checks.values())
            else "reject_or_hold"
        ),
        "claim_boundary": (
            "CPU candidate-selection audit only. Passing does not authorize a "
            "kernel push, dev run, or competition submission."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit()
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
