"""Audit a two-times line-structure attempt-2 rescue across fixed panels."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(
    ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
))

from arc2_line_structure_selector import (  # noqa: E402
    choose_line_structure_candidate,
)
from audit_nvarc_candidates import grouped_candidates  # noqa: E402


DEFAULT_OUTPUT = ROOT / "research" / "ARC2_LINE_STRUCTURE_SELECTOR_20261101.json"
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
)


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _score(submission: dict, truth: dict) -> tuple[float, set[str]]:
    solved = {
        key
        for key, target in truth.items()
        if any(
            np.array_equal(np.asarray(submission[key][slot]), np.asarray(target))
            for slot in ("attempt_1", "attempt_2")
        )
    }
    tasks = {key.rsplit("_", 1)[0] for key in truth}
    task_outputs = {}
    for key in truth:
        task = key.rsplit("_", 1)[0]
        task_outputs[task] = task_outputs.get(task, 0) + 1
    total = sum(
        sum(key.startswith(f"{task}_") for key in solved)
        / task_outputs[task]
        for task in tasks
    )
    return total, solved


def _flat(submission: dict) -> dict:
    return {
        f"{task}_{index}": output
        for task, outputs in submission.items()
        for index, output in enumerate(outputs)
    }


def evaluate_panel(
    *,
    input_dir: Path,
    inference_dir: Path,
    base_submission: Path | None = None,
    protected: frozenset[str] = frozenset(),
) -> dict:
    from arc_decoder import ArcDecoder
    from arc_loader import ArcDataset

    data = ArcDataset.from_file(
        input_dir / "arc-agi_evaluation_challenges.json"
    ).load_replies(input_dir / "arc-agi_evaluation_solutions.json")
    solutions = _read(input_dir / "arc-agi_evaluation_solutions.json")
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in solutions.items()
        for index, grid in enumerate(outputs)
    }
    decoder = ArcDecoder(data.split_multi_replies(), 2)
    decoder.load_decoded_results(str(inference_dir))
    control = (
        _read(base_submission)
        if base_submission is not None
        else data.get_submission(decoder.run_selection_algo())
    )
    treated = copy.deepcopy(control)
    flat_control = _flat(control)
    changes = []
    for key, samples in decoder.decoded_results.items():
        if key not in truth or key in protected:
            continue
        task, index_text = key.rsplit("_", 1)
        index = int(index_text)
        first = np.asarray(flat_control[key]["attempt_1"])
        second = np.asarray(flat_control[key]["attempt_2"])
        candidates = [
            group.grid for group in grouped_candidates(samples).values()
        ]
        selected, changed = choose_line_structure_candidate(
            candidates,
            first,
            second,
        )
        if changed:
            treated[task][index]["attempt_2"] = selected.tolist()
            changes.append(key)
    control_score, control_solved = _score(flat_control, truth)
    treated_flat = _flat(treated)
    treated_score, treated_solved = _score(treated_flat, truth)
    oracle = {
        key
        for key, target in truth.items()
        if any(
            np.asarray(group.grid).shape == np.asarray(target).shape
            and np.array_equal(np.asarray(group.grid), np.asarray(target))
            for group in grouped_candidates(
                decoder.decoded_results.get(key, {})
            ).values()
        )
    }
    return {
        "tasks": len(solutions),
        "outputs": len(truth),
        "control_score": control_score,
        "treated_score": treated_score,
        "delta_points": treated_score - control_score,
        "changed_outputs": changes,
        "gains": sorted(treated_solved - control_solved),
        "losses": sorted(control_solved - treated_solved),
        "recoverable_oracle": sorted(oracle - control_solved),
        "attempt_1_unchanged": all(
            treated_flat[key]["attempt_1"] == flat_control[key]["attempt_1"]
            for key in truth
        ),
    }


def audit() -> dict:
    protected = frozenset({"0934a4d8_0"})
    public = evaluate_panel(
        input_dir=ROOT / "input",
        inference_dir=LOCAL_WORK / "full_eval_passA",
        base_submission=ROOT / "research" / "submission_local_astra.json",
        protected=protected,
    )
    targeted_root = ROOT / "research" / "targeted_support_panel"
    targeted = {
        "seed_x": evaluate_panel(
            input_dir=targeted_root / "input",
            inference_dir=targeted_root / "run_x" / "inference_outputs",
        ),
        "seed_y": evaluate_panel(
            input_dir=targeted_root / "input",
            inference_dir=targeted_root / "run_y" / "inference_outputs",
        ),
    }
    stress_root = ROOT / "research" / "woguoat_pixel_stress_panel"
    stress = {
        "seed1": evaluate_panel(
            input_dir=stress_root / "input",
            inference_dir=stress_root / "inference_outputs",
        ),
        "seed2": evaluate_panel(
            input_dir=stress_root / "input",
            inference_dir=(
                ROOT / "research" / "woguoat_pixel_stress_seed2"
                / "inference_outputs"
            ),
        ),
        "seed3": evaluate_panel(
            input_dir=stress_root / "input",
            inference_dir=(
                ROOT / "research" / "woguoat_lowrank_seed3"
                / "inference_outputs"
            ),
        ),
    }
    independent = {**targeted, **stress}
    checks = {
        "public_positive": public["delta_points"] > 0,
        "public_zero_losses": not public["losses"],
        "public_attempt1_unchanged": public["attempt_1_unchanged"],
        "independent_zero_losses": all(
            not row["losses"] for row in independent.values()
        ),
        "independent_attempt1_unchanged": all(
            row["attempt_1_unchanged"] for row in independent.values()
        ),
        "independent_at_least_one_gain": any(
            row["gains"] for row in independent.values()
        ),
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_LINE_STRUCTURE_SELECTOR",
        "public": public,
        "targeted": targeted,
        "stress": stress,
        "checks": checks,
        "decision": (
            "advance_component"
            if all(checks.values())
            else "reject_line_structure_selector"
        ),
        "claim_boundary": (
            "CPU replay over frozen candidates. The rule was suggested by a "
            "public observation and is tested here on existing independent "
            "stress panels; no remote action."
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
