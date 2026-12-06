"""Select a test-matched, task-disjoint eval panel for the SFT adapter."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from src.arc2_test_matched_weights import build_test_matched_task_weights


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "research" / "arc2_nabidnur_sft_confirmation16_eval"
PILOT = {
    "2b83f449",
    "8e5c0c38",
    "31f7f899",
    "0934a4d8",
    "28a6681f",
    "dd6b8c4b",
    "135a2760",
    "1ae2feb7",
}
SEED = "conf-eval-20261101"


def _uniform(task_id: str) -> float:
    value = int(hashlib.sha256(f"{SEED}:{task_id}".encode()).hexdigest()[:16], 16)
    return (value + 1) / (2**64 + 1)


def select(
    evaluation: dict[str, dict],
    weights: dict[str, float],
    *,
    single_tasks: int = 14,
    multi_tasks: int = 2,
) -> list[str]:
    selected = []
    for multi, quota in ((False, single_tasks), (True, multi_tasks)):
        candidates = [
            task_id
            for task_id, task in evaluation.items()
            if task_id not in PILOT
            and (len(task["test"]) > 1) == multi
        ]
        ranked = sorted(
            candidates,
            key=lambda task_id: (
                -(
                    math.log(max(weights[task_id], 1e-15))
                    - math.log(-math.log(_uniform(task_id)))
                ),
                task_id,
            ),
        )
        if len(ranked) < quota:
            raise RuntimeError("confirmation category has insufficient population")
        selected.extend(ranked[:quota])
    if len(selected) != len(set(selected)):
        raise RuntimeError("confirmation tasks are not unique")
    return sorted(selected)


def build() -> dict:
    if OUTPUT_DIR.exists() and any(OUTPUT_DIR.iterdir()):
        raise RuntimeError(f"output directory is not empty: {OUTPUT_DIR}")
    evaluation = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    test = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    solutions_all = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text(
            encoding="utf-8"
        )
    )
    task_weights, weight_manifest = build_test_matched_task_weights(
        evaluation,
        test,
    )
    task_ids = select(evaluation, task_weights)
    challenges = {task_id: evaluation[task_id] for task_id in task_ids}
    solutions = {task_id: solutions_all[task_id] for task_id in task_ids}
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "challenges.json").write_text(
        json.dumps(challenges, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (OUTPUT_DIR / "solutions.json").write_text(
        json.dumps(solutions, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "registered_before_adapter_training": True,
        "seed": SEED,
        "tasks": task_ids,
        "task_count": len(task_ids),
        "test_output_count": sum(len(value) for value in solutions.values()),
        "excluded_pilot_tasks": sorted(PILOT),
        "selection_uses_answers": False,
        "task_weights": {task_id: task_weights[task_id] for task_id in task_ids},
        "weight_manifest": weight_manifest,
        "challenge_sha256": hashlib.sha256(
            (OUTPUT_DIR / "challenges.json").read_bytes()
        ).hexdigest(),
        "solution_sha256": hashlib.sha256(
            (OUTPUT_DIR / "solutions.json").read_bytes()
        ).hexdigest(),
        "selection": (
            "deterministic weighted sample without replacement within "
            "single-output and multi-output strata"
        ),
    }
    (OUTPUT_DIR / "panel_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    print(json.dumps(build(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
