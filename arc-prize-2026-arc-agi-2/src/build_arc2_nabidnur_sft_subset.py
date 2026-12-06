"""Build a deterministic task-balanced subset of the public 128k ARC2 SFT."""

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
DEFAULT_OUTPUT = (
    ROOT / "research" / "arc2_nabidnur_sft_pilot" / "train_subset.jsonl"
)
DEFAULT_MANIFEST = DEFAULT_OUTPUT.with_name("dataset_manifest.json")


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build(
    source: Path,
    output: Path,
    manifest_path: Path,
    *,
    views: tuple[int, ...],
) -> dict[str, Any]:
    if output.exists():
        raise RuntimeError(f"output already exists: {output}")
    evaluations = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    rows = []
    counts: Counter[int] = Counter()
    task_views: set[tuple[str, int]] = set()
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            task_id = row["task_id"]
            view = int(row["view"])
            if view not in views:
                continue
            key = (task_id, view)
            if key in task_views:
                raise RuntimeError(f"duplicate task/view: {key}")
            task_views.add(key)
            if task_id in evaluations:
                raise RuntimeError(f"evaluation task leakage: {task_id}")
            text = row["full_text"]
            if not text or not row["prompt"] or not row["completion"]:
                raise RuntimeError(f"incomplete SFT row: {key}")
            rows.append(
                {
                    "text": text,
                    "task_id": task_id,
                    "view": view,
                }
            )
            counts[view] += 1
    if len(counts) != len(views):
        raise RuntimeError(f"missing selected views: {dict(counts)}")
    task_count = len({row["task_id"] for row in rows})
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "".join(
            json.dumps(row, separators=(",", ":")) + "\n"
            for row in rows
        ),
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "source": str(source),
        "source_sha256": _sha(source),
        "output": str(output),
        "output_sha256": _sha(output),
        "rows": len(rows),
        "tasks": task_count,
        "views": list(views),
        "rows_per_view": dict(sorted(counts.items())),
        "evaluation_task_overlap": 0,
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--views", default="0,32,64,96")
    args = parser.parse_args()
    views = tuple(int(item) for item in args.views.split(",") if item.strip())
    if not views or len(views) != len(set(views)):
        raise SystemExit("views must be non-empty and unique")
    print(
        json.dumps(
            build(
                args.source.resolve(),
                args.output.resolve(),
                args.manifest.resolve(),
                views=views,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
