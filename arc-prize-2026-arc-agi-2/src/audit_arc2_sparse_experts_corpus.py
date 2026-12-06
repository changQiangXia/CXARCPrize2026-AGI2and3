"""Measure connector/code-pack experts over all available official splits."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from src.arc2_code_pack_expert import expert_guess as code_pack_guess
from src.arc2_connector_assembly_expert import expert_guess as connector_guess


def audit_split(
    challenges_path: Path,
    solutions_path: Path,
) -> dict:
    challenges = json.loads(challenges_path.read_text(encoding="utf-8"))
    solutions = json.loads(solutions_path.read_text(encoding="utf-8"))
    started = time.monotonic()
    report = {}
    for name, expert in (
        ("connector", connector_guess),
        ("code_pack", code_pack_guess),
    ):
        rows = []
        for task_id, task in challenges.items():
            for index, test_case in enumerate(task["test"]):
                prediction, diagnostics = expert(
                    task["train"],
                    test_case["input"],
                )
                if prediction is None:
                    continue
                rows.append(
                    {
                        "task": task_id,
                        "output": index,
                        "exact": prediction == solutions[task_id][index],
                        "diagnostics": diagnostics,
                    }
                )
        report[name] = {
            "triggered_outputs": len(rows),
            "triggered_tasks": len({row["task"] for row in rows}),
            "exact_outputs": sum(row["exact"] for row in rows),
            "wrong_outputs": sum(not row["exact"] for row in rows),
            "rows": rows,
        }
    report["tasks"] = len(challenges)
    report["elapsed_seconds"] = time.monotonic() - started
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("input"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = {
        "schema_version": 1,
        "evaluation": audit_split(
            args.root / "arc-agi_evaluation_challenges.json",
            args.root / "arc-agi_evaluation_solutions.json",
        ),
        "training": audit_split(
            args.root / "arc-agi_training_challenges.json",
            args.root / "arc-agi_training_solutions.json",
        ),
    }
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                split: {
                    name: {
                        field: result[split][name][field]
                        for field in (
                            "triggered_tasks",
                            "exact_outputs",
                            "wrong_outputs",
                        )
                    }
                    for name in ("connector", "code_pack")
                }
                for split in ("evaluation", "training")
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
