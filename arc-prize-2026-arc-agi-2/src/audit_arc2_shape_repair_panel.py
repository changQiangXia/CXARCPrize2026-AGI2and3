"""Audit matched control/shape-repair ARC2 local runs."""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from src.audit_arc2_cross_architecture_pool import (  # noqa: E402
    attempts_from_submission,
    output_weights,
    score_outputs,
)


DEFAULT_ROOT = ROOT / "research" / "arc2_shape_repair_panel"
DEFAULT_OUTPUT = ROOT / "research" / "ARC2_SHAPE_REPAIR_PANEL_20261101.json"


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _decoder_module(work_dir: Path):
    spec = importlib.util.spec_from_file_location(
        "shape_repair_decoder",
        work_dir / "arc_decoder.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load decoder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _exact(attempts: dict[str, tuple[np.ndarray, np.ndarray]], truth: dict):
    solved = set()
    for key, grids in attempts.items():
        if any(np.array_equal(grid, truth[key]) for grid in grids):
            solved.add(key)
    return solved


def _candidate_oracle(decoded_results: dict, truth: dict) -> set[str]:
    return {
        key
        for key, target in truth.items()
        if any(
            np.array_equal(np.asarray(sample["solution"]), target)
            for sample in decoded_results.get(key, {}).values()
        )
    }


def audit(root: Path = DEFAULT_ROOT) -> dict:
    control_dir = root / "control"
    treatment_dir = root / "shape_repair"
    control_submission = _read_json(control_dir / "submission.json")
    treatment_submission = _read_json(treatment_dir / "submission.json")
    tasks = sorted(control_submission)
    if set(treatment_submission) != set(tasks):
        raise RuntimeError("control/treatment task sets differ")

    solutions = _read_json(ROOT / "input" / "arc-agi_evaluation_solutions.json")
    panel_solutions = {task: solutions[task] for task in tasks}
    truth = {
        f"{task}_{index}": np.asarray(grid)
        for task, outputs in panel_solutions.items()
        for index, grid in enumerate(outputs)
    }
    weights = output_weights(panel_solutions)
    control_attempts = attempts_from_submission(control_submission)
    treatment_attempts = attempts_from_submission(treatment_submission)
    control_score, _ = score_outputs(
        {key: list(value) for key, value in control_attempts.items()},
        truth,
        weights,
        len(tasks),
    )
    treatment_score, _ = score_outputs(
        {key: list(value) for key, value in treatment_attempts.items()},
        truth,
        weights,
        len(tasks),
    )
    control_solved = _exact(control_attempts, truth)
    treatment_solved = _exact(treatment_attempts, truth)
    gained = sorted(treatment_solved - control_solved)
    lost = sorted(control_solved - treatment_solved)
    attempt1_unchanged = all(
        np.array_equal(control_attempts[key][0], treatment_attempts[key][0])
        for key in truth
    )

    module = _decoder_module(control_dir)
    sys.path.insert(0, str(control_dir))
    from arc_loader import ArcDataset  # noqa: PLC0415

    data = ArcDataset.from_file(
        ROOT / "input" / "arc-agi_evaluation_challenges.json"
    ).load_replies(
        ROOT / "input" / "arc-agi_evaluation_solutions.json"
    )
    data = data.change_keys(tasks, keep_flags=True)
    decoded = {}
    for label, work_dir in (
        ("control", control_dir),
        ("shape_repair", treatment_dir),
    ):
        decoder = module.ArcDecoder(data.split_multi_replies(), 2)
        decoder.load_decoded_results(str(work_dir / "inference_outputs"))
        decoded[label] = decoder.decoded_results
    control_oracle = _candidate_oracle(decoded["control"], truth)
    treatment_oracle = _candidate_oracle(decoded["shape_repair"], truth)
    newly_covered = sorted(treatment_oracle - control_oracle)
    lost_oracle = sorted(control_oracle - treatment_oracle)
    shape_files = sorted(
        path.name
        for path in (treatment_dir / "inference_outputs").iterdir()
        if path.is_file() and path.name.endswith(".shape")
    )
    checks = {
        "all_tasks_present": set(treatment_submission) == set(tasks),
        "attempt1_unchanged": attempt1_unchanged,
        "zero_output_losses": not lost,
        "at_least_one_net_exact_output": bool(gained),
        "activity_observed": bool(shape_files),
        "no_newly_lost_oracle": not lost_oracle,
    }
    return {
        "schema_version": 1,
        "competition": "arc-prize-2026-arc-agi-2",
        "experiment_id": "ARC2_SHAPE_REPAIR_PANEL",
        "tasks": tasks,
        "control": {
            "score": control_score,
            "solved": sorted(control_solved),
        },
        "shape_repair": {
            "score": treatment_score,
            "delta_points": treatment_score - control_score,
            "gained": gained,
            "lost": lost,
            "shape_files": shape_files,
            "newly_covered_outputs": newly_covered,
            "lost_oracle_outputs": lost_oracle,
        },
        "checks": checks,
        "ok": all(checks.values()),
        "decision": (
            "advance_shape_repair_no_dev"
            if all(checks.values())
            else "reject_or_hold_shape_repair"
        ),
        "claim_boundary": (
            "Four-task matched local TTT panel only. It does not authorize a "
            "kernel push, dev run, or scoring submission."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(args.root)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
