"""Build task-disjoint leave-one-demonstration-out ARC2 SFT data."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive" / "local_work"
if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

from arc_loader import ArcDataset, QwenFormatter  # noqa: E402
from transformers import AutoTokenizer  # noqa: E402


INPUT = ROOT / "input"
MODEL = ROOT / "models" / "qwen3_4b_grids15_sft139"
OUTPUT_DIR = ROOT / "research" / "arc2_global_meta_sft"
OUTPUT = OUTPUT_DIR / "train.jsonl"
MANIFEST = OUTPUT_DIR / "manifest.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _stable_order(task_id: str) -> str:
    return hashlib.sha256(
        f"arc2-global-meta-sft-v1|{task_id}".encode("utf-8")
    ).hexdigest()


def build(
    *,
    limit: int = 256,
    max_seq_length: int = 8192,
) -> dict:
    training = json.loads(
        (INPUT / "arc-agi_training_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    evaluation = json.loads(
        (INPUT / "arc-agi_evaluation_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    provided_test = json.loads(
        (INPUT / "arc-agi_test_challenges.json").read_text(
            encoding="utf-8"
        )
    )
    excluded = set(evaluation) | set(provided_test)
    eligible = sorted(
        (
            task_id
            for task_id, task in training.items()
            if task_id not in excluded and len(task.get("train", [])) >= 2
        ),
        key=_stable_order,
    )
    selected = eligible[:limit]
    if len(selected) != limit:
        raise RuntimeError("not enough eligible training tasks")

    tokenizer = AutoTokenizer.from_pretrained(
        str(MODEL),
        local_files_only=True,
    )
    formatter = QwenFormatter(tokenizer)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    dropped = []
    for sample_index, task_id in enumerate(selected):
        pairs = training[task_id]["train"]
        held_index = int(
            hashlib.sha256(
                f"{task_id}|heldout".encode("utf-8")
            ).hexdigest()[:8],
            16,
        ) % len(pairs)
        heldout = pairs[held_index]
        context = [
            pair
            for index, pair in enumerate(pairs)
            if index != held_index
        ]
        key = f"meta_{sample_index:04d}"
        dataset = ArcDataset(
            queries={
                key: {
                    "train": context,
                    "test": [heldout],
                }
            },
            replies={key: [heldout["output"]]},
            keys=[key],
            is_orig=True,
        )
        dataset = dataset.cut_to_len(
            formatter=formatter,
            name="text",
            max_len=max_seq_length,
        )
        if not dataset.keys:
            dropped.append(task_id)
            continue
        record = dataset.get(dataset.keys[0], formatter)
        token_count = len(tokenizer.encode(record["text"]))
        if token_count > max_seq_length:
            dropped.append(task_id)
            continue
        rows.append(
            {
                "sample_id": key,
                "task_id": task_id,
                "heldout_index": held_index,
                "context_examples": len(context),
                "token_count": token_count,
                "text": record["text"],
            }
        )
    if rows:
        OUTPUT.write_text(
            "".join(
                json.dumps(row, sort_keys=True) + "\n"
                for row in rows
            ),
            encoding="utf-8",
        )
    manifest = {
        "schema_version": 1,
        "training_tasks": len(training),
        "evaluation_tasks_excluded": len(evaluation),
        "provided_test_tasks_excluded": len(provided_test),
        "eligible_tasks": len(eligible),
        "requested_samples": limit,
        "written_samples": len(rows),
        "dropped_tasks": dropped,
        "training_task_ids": selected,
        "max_seq_length": max_seq_length,
        "min_token_count": min(
            (row["token_count"] for row in rows),
            default=0,
        ),
        "max_token_count": max(
            (row["token_count"] for row in rows),
            default=0,
        ),
        "dataset_sha256": _sha256(OUTPUT) if OUTPUT.is_file() else None,
        "leakage_checks": {
            "selected_intersects_evaluation": sorted(
                set(selected) & set(evaluation)
            ),
            "selected_intersects_provided_test": sorted(
                set(selected) & set(provided_test)
            ),
        },
    }
    MANIFEST.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=256)
    parser.add_argument("--max-seq-length", type=int, default=8192)
    args = parser.parse_args()
    print(
        json.dumps(
            build(
                limit=args.limit,
                max_seq_length=args.max_seq_length,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()

