"""Build a task-disjoint SFT corpus using the 240 scored-test-shaped tasks.

The public canonical training corpus contains the same 240 task IDs and inputs
as the scored test challenge file. They are therefore a useful stand-in for
test geometry, but only if those tasks are removed from global-adapter
training. This builder enforces that separation and exports the held-out tasks
and public answers for a later matched control/treatment panel.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "nabidnur_data"
    / "sft"
    / "train_sft128.jsonl.gz"
)
DEFAULT_OUTPUT_DIR = ROOT / "research" / "arc2_nabidnur_sft_holdout240"


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_jsonl(path: Path) -> dict[str, dict]:
    return {
        row["task_id"]: row
        for row in (
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    }


def build(
    source: Path,
    output_dir: Path,
    *,
    views: tuple[int, ...],
) -> dict[str, Any]:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(f"output directory is not empty: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    data_root = (
        ROOT
        / "research"
        / "public_refresh_20261101"
        / "nabidnur_data"
    )
    train_tasks = _load_jsonl(data_root / "train" / "train_tasks.jsonl")
    train_solutions = _load_jsonl(
        data_root / "train" / "train_solutions.jsonl"
    )
    test_challenges = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    evaluations = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    heldout_ids = set(test_challenges)
    if heldout_ids & set(evaluations):
        raise RuntimeError("test and evaluation task IDs overlap")
    missing_tasks = heldout_ids - set(train_tasks)
    missing_solutions = heldout_ids - set(train_solutions)
    if missing_tasks or missing_solutions:
        raise RuntimeError(
            "held-out provenance incomplete: "
            f"tasks={sorted(missing_tasks)} "
            f"solutions={sorted(missing_solutions)}"
        )
    for task_id, challenge in test_challenges.items():
        canonical = train_tasks[task_id]
        if canonical["test"] != challenge["test"]:
            raise RuntimeError(f"test input mismatch for {task_id}")
        if canonical["train"] != challenge["train"]:
            raise RuntimeError(f"demonstration mismatch for {task_id}")

    rows = []
    counts: Counter[int] = Counter()
    task_views: set[tuple[str, int]] = set()
    seen_train_ids = set()
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            task_id = row["task_id"]
            view = int(row["view"])
            if task_id in evaluations:
                raise RuntimeError(f"evaluation task leakage: {task_id}")
            seen_train_ids.add(task_id)
            if task_id in heldout_ids or view not in views:
                continue
            key = (task_id, view)
            if key in task_views:
                raise RuntimeError(f"duplicate task/view: {key}")
            task_views.add(key)
            if not row["prompt"] or not row["completion"] or not row["full_text"]:
                raise RuntimeError(f"incomplete SFT row: {key}")
            rows.append(
                {
                    "text": row["full_text"],
                    "task_id": task_id,
                    "view": view,
                }
            )
            counts[view] += 1
    if not heldout_ids <= seen_train_ids:
        raise RuntimeError(
            f"missing held-out source rows: {sorted(heldout_ids - seen_train_ids)}"
        )
    if len(counts) != len(views):
        raise RuntimeError(f"missing selected views: {dict(counts)}")
    treated_tasks = {row["task_id"] for row in rows}
    if treated_tasks & heldout_ids:
        raise RuntimeError("held-out task leaked into training subset")

    dataset_path = output_dir / "train_subset.jsonl"
    dataset_path.write_text(
        "".join(
            json.dumps(row, separators=(",", ":")) + "\n"
            for row in rows
        ),
        encoding="utf-8",
    )
    heldout = {
        task_id: {
            "train": train_tasks[task_id]["train"],
            "test": train_tasks[task_id]["test"],
            "solutions": train_solutions[task_id]["outputs"],
        }
        for task_id in sorted(heldout_ids)
    }
    heldout_path = output_dir / "heldout240.json"
    heldout_path.write_text(
        json.dumps(heldout, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "source": str(source),
        "source_sha256": _sha(source),
        "dataset": str(dataset_path),
        "dataset_sha256": _sha(dataset_path),
        "heldout": str(heldout_path),
        "heldout_sha256": _sha(heldout_path),
        "rows": len(rows),
        "train_tasks": len(treated_tasks),
        "heldout_tasks": len(heldout_ids),
        "heldout_test_outputs": sum(
            len(task["solutions"]) for task in heldout.values()
        ),
        "views": list(views),
        "rows_per_view": dict(sorted(counts.items())),
        "evaluation_task_overlap": 0,
        "heldout_training_task_overlap": 0,
    }
    (output_dir / "dataset_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--views", default="0,32,64,96")
    args = parser.parse_args()
    views = tuple(int(item) for item in args.views.split(",") if item.strip())
    if not views or len(views) != len(set(views)):
        raise SystemExit("views must be non-empty and unique")
    print(
        json.dumps(
            build(
                args.source.resolve(),
                args.output_dir.resolve(),
                views=views,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
