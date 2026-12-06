"""Audit the integrated V23 structural experts on public ARC-AGI-2."""

from __future__ import annotations

import hashlib
import json
import sys
import time
import types
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_arc2_koushik_v1_astra_structural_candidate import (  # noqa: E402
    NOTEBOOK_NAME,
    OUTPUT_DIR,
)


CONTROL = ROOT / "research" / "submission_local_astra.json"
CHALLENGES = ROOT / "input" / "arc-agi_evaluation_challenges.json"
SOLUTIONS = ROOT / "input" / "arc-agi_evaluation_solutions.json"
TRAINING_CHALLENGES = ROOT / "input" / "arc-agi_training_challenges.json"
TRAINING_SOLUTIONS = ROOT / "input" / "arc-agi_training_solutions.json"
OUTPUT = (
    ROOT
    / "research"
    / "ARC2_STRUCTURAL_V23_FULL_PUBLIC_AUDIT_20261101.json"
)
EXPECTED_ACTIVATIONS = ["b9e38dc0:0", "db695cfb:0"]
EXPECTED_GAINS = ["b9e38dc0_0", "db695cfb_0"]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _embedded(notebook: dict[str, Any]) -> dict[str, str]:
    modules = {}
    for cell in notebook["cells"]:
        source = _source(cell)
        if not source.startswith("%%writefile "):
            continue
        header, _, body = source.partition("\n")
        modules[header.split(maxsplit=1)[1].strip()] = body
    return modules


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _solved(submission: dict, solutions: dict) -> set[str]:
    solved = set()
    for task, grids in solutions.items():
        for index, truth in enumerate(grids):
            target = np.asarray(truth)
            row = submission[task][index]
            if any(
                np.array_equal(np.asarray(row[slot]), target)
                for slot in ("attempt_1", "attempt_2")
            ):
                solved.add(f"{task}_{index}")
    return solved


def _score(solved: set[str], solutions: dict) -> float:
    return 100.0 * float(
        np.mean(
            [
                sum(key.startswith(f"{task}_") for key in solved)
                / len(grids)
                for task, grids in solutions.items()
            ]
        )
    )


def _valid_submission(
    submission: dict,
    challenges: dict,
) -> bool:
    if set(submission) != set(challenges):
        return False
    for task, outputs in submission.items():
        if len(outputs) != len(challenges[task]["test"]):
            return False
        for row in outputs:
            for slot in ("attempt_1", "attempt_2"):
                grid = row.get(slot)
                if (
                    not isinstance(grid, list)
                    or not grid
                    or not isinstance(grid[0], list)
                ):
                    return False
                height, width = len(grid), len(grid[0])
                if not (
                    1 <= height <= 30
                    and 1 <= width <= 30
                    and all(
                        isinstance(line, list)
                        and len(line) == width
                        and all(
                            isinstance(value, int) and 0 <= value <= 9
                            for value in line
                        )
                        for line in grid
                    )
                ):
                    return False
    return True


def audit() -> dict:
    notebook_path = OUTPUT_DIR / NOTEBOOK_NAME
    notebook = _load(notebook_path)
    modules = _embedded(notebook)
    bridge_path = (
        ROOT
        / "kaggle_kernels"
        / "candidate_arc2_koushik_v1_astra_expert"
        / "local_work"
    )
    sys.path.insert(0, str(bridge_path))

    structural = types.ModuleType("new_experts")
    exec(
        compile(
            modules["new_experts.py"],
            "<new_experts.py>",
            "exec",
        ),
        structural.__dict__,
    )
    sys.modules["new_experts"] = structural
    bridge = types.ModuleType("astra_bridge_structural_audit")
    exec(
        compile(
            modules["astra_bridge.py"],
            "<astra_bridge.py>",
            "exec",
        ),
        bridge.__dict__,
    )

    challenges = _load(CHALLENGES)
    solutions = _load(SOLUTIONS)
    training_challenges = _load(TRAINING_CHALLENGES)
    training_solutions = _load(TRAINING_SOLUTIONS)
    control = _load(CONTROL)
    baseline = json.loads(json.dumps(control))

    started = time.time()
    treated, diagnostics = bridge.run_expert(
        challenges,
        baseline,
        promote=True,
        time_budget_seconds=300,
    )
    elapsed = time.time() - started

    training_started = time.time()
    training_activations = []
    training_wrong = []
    training_errors = []
    for task_id, task in training_challenges.items():
        for index, query in enumerate(task["test"]):
            try:
                prediction, info = structural.expert_guess(
                    task["train"],
                    query["input"],
                )
            except Exception as exc:
                training_errors.append(
                    f"{task_id}_{index}:{type(exc).__name__}:{exc}"
                )
                continue
            if prediction is None:
                continue
            key = f"{task_id}_{index}"
            training_activations.append(key)
            if not np.array_equal(
                np.asarray(prediction),
                np.asarray(training_solutions[task_id][index]),
            ):
                training_wrong.append(key)
    training_elapsed = time.time() - training_started

    promoted = sorted(
        key
        for key, info in diagnostics.items()
        if info.get("status") == "promoted_to_attempt_2"
    )
    control_solved = _solved(control, solutions)
    treated_solved = _solved(treated, solutions)
    gains = sorted(treated_solved - control_solved)
    losses = sorted(control_solved - treated_solved)
    attempt1_changes = [
        f"{task}_{index}"
        for task, outputs in challenges.items()
        for index in range(len(outputs["test"]))
        if treated[task][index]["attempt_1"]
        != control[task][index]["attempt_1"]
    ]
    controls = {
        "all_120_tasks_present": set(treated) == set(challenges),
        "all_172_outputs_present": sum(
            len(challenges[task]["test"]) for task in treated
        )
        == 172,
        "valid_grid_schema": _valid_submission(treated, challenges),
        "attempt1_byte_frozen": not attempt1_changes,
        "activations_exact": promoted == EXPECTED_ACTIVATIONS,
        "all_activations_exact": set(gains)
        == set(EXPECTED_GAINS)
        and not losses,
        "no_output_losses": not losses,
        "training_probe_no_errors": not training_errors,
        "training_probe_zero_false_positives": not training_wrong,
    }
    promoted_diagnostics = {
        key: diagnostics[key]
        for key in promoted
    }
    return {
        "schema_version": 1,
        "experiment_id": "ARC2_STRUCTURAL_V23_FULL_PUBLIC",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(OUTPUT_DIR),
        "notebook_sha256": _sha(notebook_path),
        "structural_source_sha256": hashlib.sha256(
            modules["new_experts.py"].encode("utf-8")
        ).hexdigest(),
        "control_submission": str(CONTROL),
        "control_submission_sha256": _sha(CONTROL),
        "scope": {
            "tasks": len(challenges),
            "outputs": sum(
                len(task["test"]) for task in challenges.values()
            ),
            "labels_opened_after_predictions_frozen": True,
            "task_id_dispatch": False,
        },
        "runtime_seconds": elapsed,
        "training_probe": {
            "tasks": len(training_challenges),
            "outputs": sum(
                len(task["test"]) for task in training_challenges.values()
            ),
            "activations": training_activations,
            "wrong": training_wrong,
            "errors": training_errors,
            "runtime_seconds": training_elapsed,
        },
        "control": {
            "score": _score(control_solved, solutions),
            "solved_count": len(control_solved),
            "solved": sorted(control_solved),
        },
        "treatment": {
            "score": _score(treated_solved, solutions),
            "delta_points": (
                _score(treated_solved, solutions)
                - _score(control_solved, solutions)
            ),
            "solved_count": len(treated_solved),
            "gains": gains,
            "losses": losses,
            "activations": promoted,
        },
        "diagnostics": promoted_diagnostics,
        "checks": controls,
        "ok": all(controls.values()),
        "decision": (
            "advance_to_user_approved_dev"
            if all(controls.values())
            else "reject_or_investigate"
        ),
        "claim_boundary": (
            "Full ARC-AGI-2 public-evaluation replay. The public score of "
            "33.89 belongs to the exact neural control; this audit measures "
            "only the CPU structural overlay. No Kaggle action was performed."
        ),
    }


def main() -> None:
    report = audit()
    OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
