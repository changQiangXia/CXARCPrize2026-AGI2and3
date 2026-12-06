"""Build a task-disjoint D4 subset with mixed colour-permutation views."""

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
    "arc2_nabidnur_holdout760_d4_mix8/train.jsonl"
)
GEOMETRIES = tuple(range(8))
PERMUTATION_SLOTS = tuple(range(16))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _stable_slot(task_id: str, geometry: int) -> int:
    text = f"arc2-d4-mix8-v1|{task_id}|{geometry}"
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % len(PERMUTATION_SLOTS)


def build(
    *,
    source: Path,
    heldout_path: Path,
    output: Path,
) -> dict:
    if output.exists():
        raise RuntimeError(f"output already exists: {output}")

    heldout = set(json.loads(heldout_path.read_text(encoding="utf-8")))
    evaluation = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    provided_test = json.loads(
        (ROOT / "input" / "arc-agi_test_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    excluded = heldout | set(evaluation) | set(provided_test)

    selected_keys: dict[str, dict[int, int]] = {}
    rows: list[dict] = []
    seen_text: set[str] = set()
    slot_counts = {
        geometry: Counter() for geometry in GEOMETRIES
    }
    tasks: set[str] = set()
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            task_id = str(row["task_id"])
            if task_id in excluded:
                continue
            geometry = int(row["geom"])
            if geometry not in GEOMETRIES:
                raise RuntimeError(f"unexpected geometry: {geometry}")
            view = int(row["view"])
            if view // 16 != geometry:
                raise RuntimeError(
                    f"view/geometry mismatch: task={task_id} "
                    f"view={view} geometry={geometry}"
                )
            slot = view % 16
            if slot not in PERMUTATION_SLOTS:
                raise RuntimeError(f"unexpected permutation slot: {slot}")

            chosen = selected_keys.setdefault(
                task_id,
                {
                    geometry: _stable_slot(task_id, geometry)
                    for geometry in GEOMETRIES
                },
            )
            if slot != chosen[geometry]:
                continue

            text = row.get("full_text", "")
            if not text or not row.get("prompt") or not row.get("completion"):
                raise RuntimeError(
                    f"incomplete SFT row: task={task_id} view={view}"
                )
            text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
            if text_hash in seen_text:
                raise RuntimeError(
                    f"duplicate text: task={task_id} view={view}"
                )
            seen_text.add(text_hash)
            rows.append(
                {
                    "text": text,
                    "task_id": task_id,
                    "geometry": geometry,
                    "permutation_slot": slot,
                    "view": view,
                }
            )
            tasks.add(task_id)
            slot_counts[geometry][slot] += 1

    expected = 760 * len(GEOMETRIES)
    if len(tasks) != 760:
        raise RuntimeError(f"expected 760 tasks, got {len(tasks)}")
    if len(rows) != expected:
        raise RuntimeError(f"expected {expected} rows, got {len(rows)}")
    if tasks & excluded:
        raise RuntimeError("held-out task leakage")
    if any(
        len(slot_counts[geometry]) != len(PERMUTATION_SLOTS)
        for geometry in GEOMETRIES
    ):
        raise RuntimeError("not every permutation slot is represented")

    rows.sort(
        key=lambda row: (
            row["task_id"],
            row["geometry"],
            row["permutation_slot"],
        )
    )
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
        "method": "task_disjoint_d4_mixed_colour_slots",
        "source": str(source),
        "source_sha256": _sha256(source),
        "heldout": str(heldout_path),
        "heldout_sha256": _sha256(heldout_path),
        "output": str(output),
        "output_sha256": _sha256(output),
        "output_bytes": output.stat().st_size,
        "tasks": len(tasks),
        "rows": len(rows),
        "geometries": list(GEOMETRIES),
        "permutation_slots": list(PERMUTATION_SLOTS),
        "slot_selection": "sha256(arc2-d4-mix8-v1|task_id|geometry) mod 16",
        "rows_per_geometry": {
            str(geometry): sum(slot_counts[geometry].values())
            for geometry in GEOMETRIES
        },
        "slot_counts": {
            str(geometry): {
                str(slot): slot_counts[geometry][slot]
                for slot in PERMUTATION_SLOTS
            }
            for geometry in GEOMETRIES
        },
        "evaluation_task_overlap": sorted(tasks & set(evaluation)),
        "provided_test_task_overlap": sorted(tasks & set(provided_test)),
        "heldout_task_overlap": sorted(tasks & heldout),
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
    args = parser.parse_args()
    print(
        json.dumps(
            build(
                source=args.source.resolve(),
                heldout_path=args.heldout.resolve(),
                output=args.output.resolve(),
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
