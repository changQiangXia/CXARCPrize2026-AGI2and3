"""Build a task-disjoint 32-task replication panel from the 240 heldout tasks."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
HELDOUT = ROOT / "research" / "arc2_nabidnur_sft_holdout240" / "heldout240.json"
CONFIRMATION24 = ROOT / "research" / "arc2_nabidnur_sft_confirmation24"
CONFIRMATION16 = ROOT / "research" / "arc2_nabidnur_sft_confirmation16_eval"
OUTPUT = ROOT / "research" / "arc2_nabidnur_replication32"
SEED = "arc2-nabidnur-replication32-20261101"


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _area(task: dict) -> int:
    return max(int(np.asarray(pair["input"]).size) for pair in task["train"])


def _largest_remainder(counts: dict[int, int], total: int) -> dict[int, int]:
    source = sum(counts.values())
    raw = {key: total * value / source for key, value in counts.items()}
    quota = {key: math.floor(value) for key, value in raw.items()}
    remaining = total - sum(quota.values())
    order = sorted(
        raw,
        key=lambda key: (-(raw[key] - quota[key]), key),
    )
    for key in order[:remaining]:
        quota[key] += 1
    return quota


def _stable(task_id: str, category: str) -> str:
    return hashlib.sha256(f"{SEED}:{category}:{task_id}".encode()).hexdigest()


def build(heldout_path: Path, output_dir: Path, total: int) -> dict:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(f"output directory is not empty: {output_dir}")
    heldout = _load(heldout_path)
    excluded = set(heldout) & set(_load(CONFIRMATION24 / "solutions.json"))
    excluded |= set(heldout) & set(_load(CONFIRMATION16 / "solutions.json"))
    # Keep the 24 and 16 panels disjoint from the replication panel.
    excluded = {
        task_id for task_id in excluded
        if task_id in heldout
    }
    unavailable = set(heldout) - excluded
    test = _load(ROOT / "input" / "arc-agi_test_challenges.json")
    areas = np.asarray([_area(task) for task in test.values()], dtype=float)
    edges = np.quantile(areas, (0.25, 0.5, 0.75))
    populations: dict[bool, dict[int, list[str]]] = {
        False: defaultdict(list),
        True: defaultdict(list),
    }
    for task_id in sorted(unavailable):
        task = heldout[task_id]
        multi = len(task["solutions"]) > 1
        area = _area(task)
        bin_id = int(np.searchsorted(edges, area, side="right"))
        populations[multi][bin_id].append(task_id)
    multi_population = sum(len(values) for values in populations[True].values())
    multi_quota = round(total * multi_population / len(unavailable))
    quotas = {
        False: _largest_remainder(
            {key: len(value) for key, value in populations[False].items()},
            total - multi_quota,
        ),
        True: _largest_remainder(
            {key: len(value) for key, value in populations[True].items()},
            multi_quota,
        ),
    }
    selected: list[str] = []
    for multi in (False, True):
        for category, quota in sorted(quotas[multi].items()):
            candidates = sorted(
                populations[multi].get(category, []),
                key=lambda task_id: _stable(
                    task_id,
                    f"multi={int(multi)}:area={category}",
                ),
            )
            if len(candidates) < quota:
                raise RuntimeError(f"insufficient population: {multi}/{category}")
            selected.extend(candidates[:quota])
    if len(selected) != total or len(set(selected)) != total:
        raise RuntimeError("replication selection is incomplete or duplicated")
    output_dir.mkdir(parents=True, exist_ok=True)
    challenges = {
        task_id: {
            "train": heldout[task_id]["train"],
            "test": heldout[task_id]["test"],
        }
        for task_id in sorted(selected)
    }
    solutions = {
        task_id: heldout[task_id]["solutions"]
        for task_id in sorted(selected)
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
        "seed": SEED,
        "source": str(heldout_path),
        "tasks": sorted(selected),
        "task_count": len(selected),
        "test_output_count": sum(len(value) for value in solutions.values()),
        "excluded_panels": [
            str(CONFIRMATION24),
            str(CONFIRMATION16),
        ],
        "excluded_task_count": len(excluded),
        "selection_uses_answers": False,
        "labels_used_only_for_post_prediction_scoring": True,
        "challenge_sha256": hashlib.sha256(
            (output_dir / "challenges.json").read_bytes()
        ).hexdigest(),
        "solution_sha256": hashlib.sha256(
            (output_dir / "solutions.json").read_bytes()
        ).hexdigest(),
    }
    (output_dir / "panel_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--heldout", type=Path, default=HELDOUT)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--tasks", type=int, default=32)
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
