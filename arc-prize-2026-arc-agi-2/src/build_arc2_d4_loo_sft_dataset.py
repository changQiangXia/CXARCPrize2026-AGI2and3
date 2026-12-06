"""Build task-disjoint, D4-augmented leave-one-demonstration-out ARC2 SFT."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import random
import sys
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

from arc_loader import ArcDataset, QwenFormatter  # noqa: E402
from transformers import AutoTokenizer  # noqa: E402


INPUT = ROOT / "input"
MODEL = ROOT / "models" / "qwen3_4b_grids15_sft139"
DEFAULT_OUTPUT_DIR = Path("/root/arc2_artifacts/datasets/arc2_d4_loo_holdout240")
GEOMETRIES = (
    "identity",
    "rot90",
    "rot180",
    "rot270",
    "transpose",
    "transpose.rot90",
    "transpose.rot180",
    "transpose.rot270",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _stable_seed(*parts: object) -> int:
    text = "|".join(str(part) for part in parts)
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], 16)


def _apply_geometry(grid: list[list[int]], geometry: str) -> list[list[int]]:
    value = np.asarray(grid, dtype=np.int8)
    for operation in geometry.split("."):
        if operation == "identity":
            continue
        if operation == "rot90":
            value = np.rot90(value, 1)
        elif operation == "rot180":
            value = np.rot90(value, 2)
        elif operation == "rot270":
            value = np.rot90(value, 3)
        elif operation == "transpose":
            value = value.T
        else:
            raise ValueError(f"unknown geometry operation: {operation}")
    return value.astype(int).tolist()


def _colour_permutation(seed: int) -> tuple[int, ...]:
    permutation = list(range(10))
    random.Random(seed).shuffle(permutation)
    return tuple(permutation)


def _apply_colours(grid: list[list[int]], permutation: tuple[int, ...]) -> list[list[int]]:
    return [
        [permutation[int(value)] for value in row]
        for row in grid
    ]


def _transform_grid(
    grid: list[list[int]],
    geometry: str,
    permutation: tuple[int, ...],
) -> list[list[int]]:
    return _apply_colours(_apply_geometry(grid, geometry), permutation)


def _transform_pairs(
    pairs: list[dict[str, list[list[int]]]],
    geometry: str,
    permutation: tuple[int, ...],
) -> list[dict[str, list[list[int]]]]:
    return [
        {
            "input": _transform_grid(pair["input"], geometry, permutation),
            "output": _transform_grid(pair["output"], geometry, permutation),
        }
        for pair in pairs
    ]


def build(
    *,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    max_tasks: int = 0,
    max_seq_length: int = 8192,
    geometries: tuple[str, ...] = GEOMETRIES,
) -> dict[str, Any]:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(f"output directory is not empty: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    training = json.loads(
        (INPUT / "arc-agi_training_challenges.json").read_text(encoding="utf-8")
    )
    evaluation = json.loads(
        (INPUT / "arc-agi_evaluation_challenges.json").read_text(encoding="utf-8")
    )
    provided_test = json.loads(
        (INPUT / "arc-agi_test_challenges.json").read_text(encoding="utf-8")
    )
    excluded = set(evaluation) | set(provided_test)
    eligible = sorted(
        task_id
        for task_id, task in training.items()
        if task_id not in excluded and len(task.get("train", [])) >= 2
    )
    if max_tasks:
        eligible = eligible[:max_tasks]
    if not eligible:
        raise RuntimeError("no eligible tasks")

    tokenizer = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
    formatter = QwenFormatter(tokenizer)
    rows: list[dict[str, Any]] = []
    seen_text: set[str] = set()
    dropped: list[dict[str, str]] = []
    task_counts: dict[str, int] = {}
    geometry_counts = {geometry: 0 for geometry in geometries}

    for task_id in eligible:
        task = training[task_id]
        pairs = task["train"]
        for heldout_index in range(len(pairs)):
            context = [
                pair for index, pair in enumerate(pairs)
                if index != heldout_index
            ]
            heldout = pairs[heldout_index]
            for geometry_index, geometry in enumerate(geometries):
                seed = _stable_seed(task_id, heldout_index, geometry_index)
                permutation = _colour_permutation(seed)
                transformed_context = _transform_pairs(
                    context, geometry, permutation
                )
                transformed_query = {
                    "input": _transform_grid(
                        heldout["input"], geometry, permutation
                    )
                }
                transformed_output = _transform_grid(
                    heldout["output"], geometry, permutation
                )
                key = (
                    f"loo_{task_id}_{heldout_index}_"
                    f"{geometry.replace('.', '_')}"
                )
                dataset = ArcDataset(
                    queries={
                        key: {
                            "train": transformed_context,
                            "test": [transformed_query],
                        }
                    },
                    replies={key: [transformed_output]},
                    keys=[key],
                    is_orig=True,
                )
                try:
                    dataset = dataset.cut_to_len(
                        formatter=formatter,
                        name="text",
                        max_len=max_seq_length,
                    )
                except ValueError as error:
                    dropped.append(
                        {
                            "sample_id": key,
                            "reason": f"length: {error}",
                        }
                    )
                    continue
                if not dataset.keys:
                    dropped.append(
                        {
                            "sample_id": key,
                            "reason": "empty_after_truncation",
                        }
                    )
                    continue
                record = dataset.get(dataset.keys[0], formatter)
                text = record["text"]
                text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
                if text_hash in seen_text:
                    dropped.append(
                        {
                            "sample_id": key,
                            "reason": "duplicate_text",
                        }
                    )
                    continue
                seen_text.add(text_hash)
                token_count = len(tokenizer.encode(text))
                if token_count > max_seq_length:
                    dropped.append(
                        {
                            "sample_id": key,
                            "reason": "token_count",
                        }
                    )
                    continue
                rows.append(
                    {
                        "sample_id": key,
                        "task_id": task_id,
                        "heldout_index": heldout_index,
                        "context_examples": len(transformed_context),
                        "geometry": geometry,
                        "colour_permutation": list(permutation),
                        "token_count": token_count,
                        "text_sha256": text_hash,
                        "text": text,
                    }
                )
                task_counts[task_id] = task_counts.get(task_id, 0) + 1
                geometry_counts[geometry] += 1

    random.Random(_stable_seed("arc2-d4-loo-order-v1")).shuffle(rows)
    dataset_path = output_dir / "train.jsonl"
    dataset_path.write_text(
        "".join(
            json.dumps(row, separators=(",", ":")) + "\n"
            for row in rows
        ),
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "method": "leave_one_demonstration_out_d4_meta_sft",
        "source": {
            "training_challenges": str(
                INPUT / "arc-agi_training_challenges.json"
            ),
            "training_challenges_sha256": _sha256(
                INPUT / "arc-agi_training_challenges.json"
            ),
            "evaluation_challenges": str(
                INPUT / "arc-agi_evaluation_challenges.json"
            ),
            "evaluation_challenges_sha256": _sha256(
                INPUT / "arc-agi_evaluation_challenges.json"
            ),
            "provided_test_challenges": str(
                INPUT / "arc-agi_test_challenges.json"
            ),
            "provided_test_challenges_sha256": _sha256(
                INPUT / "arc-agi_test_challenges.json"
            ),
        },
        "eligible_tasks": len(eligible),
        "excluded_evaluation_tasks": len(evaluation),
        "excluded_provided_test_tasks": len(provided_test),
        "max_tasks": max_tasks,
        "max_seq_length": max_seq_length,
        "geometries": list(geometries),
        "rows": len(rows),
        "rows_per_geometry": geometry_counts,
        "tasks_with_rows": len(task_counts),
        "rows_per_task": {
            "min": min(task_counts.values(), default=0),
            "max": max(task_counts.values(), default=0),
        },
        "dropped_samples": len(dropped),
        "dropped_examples": dropped[:100],
        "token_count": {
            "min": min((row["token_count"] for row in rows), default=0),
            "max": max((row["token_count"] for row in rows), default=0),
        },
        "dataset": str(dataset_path),
        "dataset_bytes": dataset_path.stat().st_size,
        "dataset_sha256": _sha256(dataset_path),
        "leakage_checks": {
            "task_ids_intersect_evaluation": sorted(
                set(task_counts) & set(evaluation)
            ),
            "task_ids_intersect_provided_test": sorted(
                set(task_counts) & set(provided_test)
            ),
        },
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--max-tasks", type=int, default=0)
    parser.add_argument("--max-seq-length", type=int, default=8192)
    parser.add_argument(
        "--geometries",
        default=",".join(GEOMETRIES),
        help="comma-separated entries from the supported D4 geometry list",
    )
    args = parser.parse_args()
    geometries = tuple(
        item.strip() for item in args.geometries.split(",") if item.strip()
    )
    unknown = sorted(set(geometries) - set(GEOMETRIES))
    if not geometries or unknown:
        raise SystemExit(f"invalid geometries: {unknown or geometries}")
    print(
        json.dumps(
            build(
                output_dir=args.output_dir.resolve(),
                max_tasks=args.max_tasks,
                max_seq_length=args.max_seq_length,
                geometries=geometries,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
