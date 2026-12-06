"""Build a task-held-out ARC2 SFT subset with an alternate colour permutation."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = (
    ROOT
    / "research"
    / "public_refresh_20261101"
    / "nabidnur_data"
    / "sft"
    / "train_sft128.jsonl.gz"
)
DEFAULT_HELDOUT = (
    ROOT
    / "research"
    / "arc2_nabidnur_sft_holdout240_d4"
    / "heldout240.json"
)
DEFAULT_OUTPUT = Path(
    "/root/arc2_artifacts/datasets/"
    "arc2_nabidnur_holdout760_d4_perm1/train.jsonl"
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build(
    source: Path,
    heldout_path: Path,
    output: Path,
    views: tuple[int, ...],
) -> dict:
    if output.exists():
        raise RuntimeError(f"output already exists: {output}")
    evaluation = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    heldout = json.loads(heldout_path.read_text(encoding="utf-8"))
    excluded = set(evaluation) | set(heldout)
    rows = []
    counts: Counter[int] = Counter()
    task_views: set[tuple[str, int]] = set()
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            task_id = row["task_id"]
            view = int(row["view"])
            if task_id in excluded or view not in views:
                continue
            key = (task_id, view)
            if key in task_views:
                raise RuntimeError(f"duplicate task/view: {key}")
            task_views.add(key)
            text = row.get("full_text", "")
            if not text or not row.get("prompt") or not row.get("completion"):
                raise RuntimeError(f"incomplete SFT row: {key}")
            rows.append({"text": text, "task_id": task_id, "view": view})
            counts[view] += 1
    if set(counts) != set(views):
        raise RuntimeError(f"missing selected views: {dict(counts)}")
    tasks = {row["task_id"] for row in rows}
    if len(tasks) != 760:
        raise RuntimeError(f"expected 760 tasks, got {len(tasks)}")
    if tasks & excluded:
        raise RuntimeError("held-out task leakage")
    if len(rows) != 760 * len(views):
        raise RuntimeError(f"unexpected row count: {len(rows)}")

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
        "source_sha256": _sha256(source),
        "heldout": str(heldout_path),
        "heldout_sha256": _sha256(heldout_path),
        "output": str(output),
        "output_sha256": _sha256(output),
        "rows": len(rows),
        "tasks": len(tasks),
        "views": list(views),
        "rows_per_view": dict(sorted(counts.items())),
        "evaluation_task_overlap": 0,
        "heldout_task_overlap": 0,
    }
    (output.parent / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--heldout", type=Path, default=DEFAULT_HELDOUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--views",
        default="1,17,33,49,65,81,97,113",
    )
    args = parser.parse_args()
    views = tuple(
        int(item) for item in args.views.split(",") if item.strip()
    )
    if len(views) != 8 or len(set(views)) != 8:
        raise SystemExit("exactly eight unique views are required")
    print(
        json.dumps(
            build(
                args.source.resolve(),
                args.heldout.resolve(),
                args.output.resolve(),
                views,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
