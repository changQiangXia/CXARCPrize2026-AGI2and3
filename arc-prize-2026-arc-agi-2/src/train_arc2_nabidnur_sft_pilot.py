"""Wrapper for the public 128k-corpus ARC2 global LoRA pilot."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.update(
    {
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_DATASETS_OFFLINE": "1",
        "UNSLOTH_DISABLE_STATISTICS": "1",
        "OMP_NUM_THREADS": "12",
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
    }
)

import src.train_arc2_global_meta_sft as trainer  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--data",
        type=Path,
        default=(
            ROOT
            / "research"
            / "arc2_nabidnur_sft_pilot"
            / "train_subset.jsonl"
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=(
            ROOT
            / "models"
            / "arc2_nabidnur_sft4000_steps2000_rank256"
        ),
    )
    parser.add_argument("--max-steps", type=int, default=2000)
    parser.add_argument("--learning-rate", type=float, default=3e-5)
    parser.add_argument("--init-adapter", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    data = args.data.resolve()
    if not data.is_file():
        raise SystemExit(f"missing dataset: {data}")
    trainer.DATASET = data
    manifest = trainer.train(
        args.output.resolve(),
        max_steps=args.max_steps,
        learning_rate=args.learning_rate,
        init_adapter=(
            args.init_adapter.resolve()
            if args.init_adapter is not None
            else None
        ),
        seed=args.seed,
    )
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
