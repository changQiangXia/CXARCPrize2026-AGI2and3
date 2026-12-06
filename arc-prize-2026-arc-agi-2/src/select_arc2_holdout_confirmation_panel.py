"""Select a deterministic scored-test-shaped confirmation panel.

The 240 held-out tasks mirror the scored challenge distribution. This selector
uses challenge geometry only, stratifies by output count and input-area
quartiles, and chooses 24 tasks before any adapter is trained or run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HELDOUT = (
    ROOT
    / "research"
    / "arc2_nabidnur_sft_holdout240"
    / "heldout240.json"
)
DEFAULT_OUTPUT_DIR = (
    ROOT / "research" / "arc2_nabidnur_sft_confirmation24"
)
SEED = "arc2-nabidnur-confirmation-20261101"


def _input_area(task: dict[str, Any]) -> int:
    return max(
        int(np.asarray(pair["input"]).size)
        for pair in task["train"]
    )


def _largest_remainder(
    category_counts: dict[int, int],
    total: int,
) -> dict[int, int]:
    if total > sum(category_counts.values()):
        raise ValueError("quota exceeds category population")
    source_total = sum(category_counts.values())
    raw = {
        category: total * count / source_total
        for category, count in category_counts.items()
    }
    quota = {category: int(math.floor(value)) for category, value in raw.items()}
    remainder = total - sum(quota.values())
    order = sorted(
        raw,
        key=lambda category: (
            -(raw[category] - quota[category]),
            category,
        ),
    )
    for category in order[:remainder]:
        quota[category] += 1
    return quota


def _stable_order(task_id: str, category: str) -> str:
    return hashlib.sha256(f"{SEED}:{category}:{task_id}".encode()).hexdigest()


def select(heldout: dict[str, dict], total: int = 24) -> list[str]:
    test_challenges = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    areas = np.asarray(
        [_input_area(task) for task in test_challenges.values()],
        dtype=float,
    )
    area_edges = np.quantile(areas, (0.25, 0.5, 0.75))

    def expand(task: dict) -> dict[str, Any]:
        return {
            "input_count": len(task["train"]),
            "test_input_count": len(task["test"]),
            "test_output_count": len(task["solutions"]),
        }

    populations: dict[bool, dict[int, list[str]]] = {
        False: defaultdict(list),
        True: defaultdict(list),
    }
    for task_id, task in heldout.items():
        expanded = expand(task)
        multi = expanded["test_output_count"] > 1
        area = _input_area(task)
        area_bin = int(np.searchsorted(area_edges, area, side="right"))
        populations[multi][area_bin].append(task_id)

    multi_total = sum(len(ids) for ids in populations[True].values())
    target_multi = round(total * multi_total / len(heldout))
    quotas = {
        False: _largest_remainder(
            {category: len(ids) for category, ids in populations[False].items()},
            total - target_multi,
        ),
        True: _largest_remainder(
            {category: len(ids) for category, ids in populations[True].items()},
            target_multi,
        ),
    }
    selected = []
    for multi in (False, True):
        for category, quota in sorted(quotas[multi].items()):
            candidates = sorted(
                populations[multi].get(category, []),
                key=lambda task_id: _stable_order(
                    task_id,
                    f"multi={int(multi)}:area={category}",
                ),
            )
            if len(candidates) < quota:
                raise RuntimeError(
                    f"insufficient population for multi={multi} area={category}"
                )
            selected.extend(candidates[:quota])
    if len(selected) != total or len(set(selected)) != total:
        raise RuntimeError("confirmation selection is incomplete or duplicated")
    return sorted(selected)


def build(heldout_path: Path, output_dir: Path, total: int) -> dict[str, Any]:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(f"output directory is not empty: {output_dir}")
    heldout = json.loads(heldout_path.read_text(encoding="utf-8"))
    task_ids = select(heldout, total)
    output_dir.mkdir(parents=True, exist_ok=True)
    challenges = {
        task_id: {
            "train": heldout[task_id]["train"],
            "test": heldout[task_id]["test"],
        }
        for task_id in task_ids
    }
    solutions = {
        task_id: heldout[task_id]["solutions"]
        for task_id in task_ids
    }
    (output_dir / "challenges.json").write_text(
        json.dumps(challenges, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output_dir / "solutions.json").write_text(
        json.dumps(solutions, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "registered_before_adapter_training": True,
        "source": str(heldout_path),
        "seed": SEED,
        "tasks": task_ids,
        "task_count": len(task_ids),
        "test_output_count": sum(len(value) for value in solutions.values()),
        "challenge_sha256": hashlib.sha256(
            (output_dir / "challenges.json").read_bytes()
        ).hexdigest(),
        "solution_sha256": hashlib.sha256(
            (output_dir / "solutions.json").read_bytes()
        ).hexdigest(),
        "selection_features": {
            task_id: {
                "test_outputs": len(solutions[task_id]),
                "max_train_input_area": _input_area(heldout[task_id]),
            }
            for task_id in task_ids
        },
        "selection_uses_answers": False,
        "labels_used_only_for_post_prediction_scoring": True,
    }
    (output_dir / "panel_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--heldout", type=Path, default=DEFAULT_HELDOUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--tasks", type=int, default=24)
    args = parser.parse_args()
    print(
        json.dumps(
            build(
                args.heldout.resolve(),
                args.output_dir.resolve(),
                args.tasks,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
