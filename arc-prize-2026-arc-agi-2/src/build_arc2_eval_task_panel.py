"""Materialize a fixed ARC2 public-evaluation panel from explicit task IDs."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "input"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def build(output_dir: Path, tasks: list[str]) -> dict[str, Any]:
    if not tasks or len(tasks) != len(set(tasks)):
        raise RuntimeError("tasks must be non-empty and unique")
    challenges_path = INPUT / "arc-agi_evaluation_challenges.json"
    solutions_path = INPUT / "arc-agi_evaluation_solutions.json"
    challenges = json.loads(challenges_path.read_text(encoding="utf-8"))
    solutions = json.loads(solutions_path.read_text(encoding="utf-8"))
    missing = sorted(set(tasks) - set(challenges))
    if missing:
        raise RuntimeError(f"unknown evaluation tasks: {missing}")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(f"output directory is not empty: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    panel_challenges = {task: challenges[task] for task in tasks}
    panel_solutions = {task: solutions[task] for task in tasks}
    challenge_path = output_dir / "challenges.json"
    solution_path = output_dir / "solutions.json"
    _write_json(challenge_path, panel_challenges)
    _write_json(solution_path, panel_solutions)
    manifest = {
        "schema_version": 1,
        "selection": "explicit_task_ids_fixed_before_adapter_inference",
        "selection_uses_answers": False,
        "tasks": tasks,
        "task_count": len(tasks),
        "test_output_count": sum(
            len(task["test"]) for task in panel_challenges.values()
        ),
        "challenges": str(challenge_path),
        "challenge_sha256": _sha256(challenge_path),
        "solutions": str(solution_path),
        "solution_sha256": _sha256(solution_path),
        "source_challenge_sha256": _sha256(challenges_path),
        "source_solution_sha256": _sha256(solutions_path),
    }
    _write_json(output_dir / "panel_manifest.json", manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--tasks", required=True)
    args = parser.parse_args()
    tasks = [item.strip() for item in args.tasks.split(",") if item.strip()]
    print(
        json.dumps(
            build(args.output_dir.resolve(), tasks),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
