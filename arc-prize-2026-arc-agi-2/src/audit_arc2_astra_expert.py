"""Run the conservative Evgen/Astra D4 expert against a local ARC2 submission."""

from __future__ import annotations

import argparse
import json
import sys
import types
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_NOTEBOOK = (
    ROOT
    / "research"
    / "kernels"
    / "evgendvorkin-boyko-nvarc"
    / "arc-2-2026-4-4-local-boyko-nvarc.ipynb"
)
DEFAULT_BASELINE = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
    / "submission_full_eval_passA.json"
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC2_ASTRA_LOCAL_AUDIT.json"
DEFAULT_SUBMISSION = ROOT / "research" / "submission_local_astra.json"
MODULE_NAMES = ("arc2_d4_tools.py", "candidate_solver.py", "astra_bridge.py")


def _module_sources(notebook: Path) -> dict[str, str]:
    payload = json.loads(notebook.read_text(encoding="utf-8"))
    sources = {}
    for cell in payload["cells"]:
        text = "".join(cell.get("source") or [])
        if not text.startswith("%%writefile "):
            continue
        header, _, body = text.partition("\n")
        name = header.split(maxsplit=1)[1].strip()
        if name in MODULE_NAMES:
            sources[name] = body
    missing = sorted(set(MODULE_NAMES) - set(sources))
    if missing:
        raise RuntimeError(f"missing expert modules: {missing}")
    return sources


def _load_module(name: str, source: str):
    module = types.ModuleType(name)
    module.__file__ = f"<{name}>"
    sys.modules[name] = module
    exec(compile(source, f"<{name}>", "exec"), module.__dict__)
    return module


def _valid_grid(grid: Any) -> bool:
    if not isinstance(grid, list) or not grid or not isinstance(grid[0], list):
        return False
    width = len(grid[0])
    return (
        1 <= len(grid) <= 30
        and 1 <= width <= 30
        and all(
            len(row) == width
            and all(isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 9 for value in row)
            for row in grid
        )
    )


def _score(submission: dict[str, Any], solutions: dict[str, Any]) -> dict[str, Any]:
    task_units = 0.0
    solved_outputs = []
    task_scores = {}
    for task_id, expected_outputs in solutions.items():
        task_score = 0.0
        for index, expected in enumerate(expected_outputs):
            output = submission[task_id][index]
            if any(
                np.array_equal(np.asarray(output[attempt]), np.asarray(expected))
                for attempt in ("attempt_1", "attempt_2")
            ):
                weight = 1.0 / len(expected_outputs)
                task_units += weight
                task_score += weight
                solved_outputs.append(f"{task_id}_{index}")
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


def run(
    notebook: Path,
    baseline_path: Path,
    input_dir: Path,
    output: Path,
    submission_path: Path,
    *,
    promote: bool,
    budget_seconds: int,
) -> dict[str, Any]:
    sources = _module_sources(notebook)
    _load_module("arc2_d4_tools", sources["arc2_d4_tools.py"])
    _load_module("candidate_solver", sources["candidate_solver.py"])
    bridge = _load_module("astra_bridge", sources["astra_bridge.py"])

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
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    updated, diagnostics = bridge.run_expert(
        challenges,
        baseline,
        promote=promote,
        time_budget_seconds=budget_seconds,
    )
    if set(updated) != set(baseline):
        raise RuntimeError("expert changed task set")
    for task_id in baseline:
        if len(updated[task_id]) != len(baseline[task_id]):
            raise RuntimeError(f"expert changed output count for {task_id}")
        for after, before in zip(updated[task_id], baseline[task_id]):
            if after["attempt_1"] != before["attempt_1"]:
                raise RuntimeError(f"expert changed attempt_1 for {task_id}")
            if not all(_valid_grid(after[name]) for name in ("attempt_1", "attempt_2")):
                raise RuntimeError(f"expert produced invalid grid for {task_id}")

    before = _score(baseline, solutions)
    after = _score(updated, solutions)
    gained = sorted(set(after["solved_outputs"]) - set(before["solved_outputs"]))
    lost = sorted(set(before["solved_outputs"]) - set(after["solved_outputs"]))
    promoted = sorted(
        key
        for key, info in diagnostics.items()
        if info.get("status") == "promoted_to_attempt_2"
    )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "notebook": str(notebook.resolve()),
        "baseline_submission": str(baseline_path.resolve()),
        "promote": promote,
        "budget_seconds": budget_seconds,
        "tasks": len(challenges),
        "outputs": sum(len(task["test"]) for task in challenges.values()),
        "status_counts": {
            status: sum(
                1 for info in diagnostics.values() if info.get("status") == status
            )
            for status in sorted(
                {str(info.get("status")) for info in diagnostics.values()}
            )
        },
        "promoted_keys": promoted,
        "gained_outputs": gained,
        "lost_outputs": lost,
        "before": {k: v for k, v in before.items() if k != "task_scores"},
        "after": {k: v for k, v in after.items() if k != "task_scores"},
        "delta_task_units": after["task_units"] - before["task_units"],
        "delta_points": after["percentage"] - before["percentage"],
        "diagnostics": diagnostics,
        "claim_boundary": (
            "CPU-only local paired postprocessing audit on public evaluation "
            "tasks. Hidden-test transfer remains unmeasured."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    submission_path.parent.mkdir(parents=True, exist_ok=True)
    submission_path.write_text(
        json.dumps(updated, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--notebook", type=Path, default=DEFAULT_NOTEBOOK)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "input")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--submission", type=Path, default=DEFAULT_SUBMISSION)
    parser.add_argument("--shadow", action="store_true")
    parser.add_argument("--budget-seconds", type=int, default=300)
    args = parser.parse_args()
    report = run(
        args.notebook,
        args.baseline,
        args.input_dir,
        args.output,
        args.submission,
        promote=not args.shadow,
        budget_seconds=args.budget_seconds,
    )
    print(
        json.dumps(
            {
                "before": report["before"],
                "after": report["after"],
                "delta_points": report["delta_points"],
                "promoted": len(report["promoted_keys"]),
                "gained": report["gained_outputs"],
                "lost": report["lost_outputs"],
                "status_counts": report["status_counts"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
