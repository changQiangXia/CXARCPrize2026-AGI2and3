"""Audit a reverse-task verifier for ARC2 candidate selection.

The verifier reverses every demonstration pair, treats a candidate output as the
query, and scores the likelihood of reconstructing the true test input. Labels
are used only after all reverse scores have been computed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import zlib
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCAL_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "local_work"
)
if str(LOCAL_WORK) not in sys.path:
    sys.path.insert(0, str(LOCAL_WORK))

from arc_decoder import getter_kgmon, hashable  # noqa: E402


SELECTION_KEYS = (
    "142ca369_0",
    "20270e3b_0",
    "3dc255db_0",
    "4c7dc4dd_0",
    "4c7dc4dd_1",
    "58490d8a_0",
    "78332cb0_0",
    "800d221b_0",
    "8f215267_0",
    "a395ee82_0",
    "b5ca7ac4_0",
    "b6f77b65_0",
    "b9e38dc0_0",
    "c7f57c3e_0",
    "d59b0160_0",
    "dfadab01_0",
)


def _stable_seed(key: str, offset: int = 0) -> int:
    return (zlib.crc32(key.encode("utf-8")) + offset) % (1024**2)


def _load_candidates(
    archive: Path,
) -> dict[str, dict[str, dict[str, Any]]]:
    import bz2
    import pickle
    import tarfile

    result: dict[str, dict[str, dict[str, Any]]] = {}
    with tarfile.open(archive) as tar:
        for member in tar.getmembers():
            if not member.isfile():
                continue
            name = Path(member.name).name
            payload = tar.extractfile(member)
            if payload is None:
                continue
            outputs = pickle.loads(bz2.decompress(payload.read()))
            output_key = name.split(".")[0]
            for index, sample in enumerate(outputs):
                result.setdefault(output_key, {})[
                    f"{name}.out{index}"
                ] = sample
    return result


def _top_candidates(
    samples: dict[str, dict[str, Any]],
    limit: int,
) -> list[np.ndarray]:
    groups: dict[tuple[tuple[int, ...], ...], list[dict[str, Any]]] = (
        defaultdict(list)
    )
    for sample in samples.values():
        groups[hashable(sample["solution"])].append(sample)
    ranked = sorted(
        (
            (getter_kgmon(group), np.asarray(key, dtype=int))
            for key, group in groups.items()
        ),
        key=lambda item: (-float(item[0]), tuple(map(tuple, item[1]))),
    )
    return [grid for _, grid in ranked[:limit]]


def _score_reverse(
    train: list[dict[str, Any]],
    candidate: list[list[int]],
    test_input: list[list[int]],
    *,
    formatter: Any,
    tokenizer: Any,
    model: Any,
    seed_key: str,
    seed_offset: int,
    views: int,
    max_seq_length: int,
    max_new_tokens: int,
) -> float:
    from arc_loader import ArcDataset
    from arc_solver import calc_scores

    reversed_train = [
        {"input": pair["output"], "output": pair["input"]}
        for pair in train
    ]
    key = "reverse"
    dataset = ArcDataset(
        keys=[key],
        queries={
            key: {
                "train": reversed_train,
                "test": [{"input": candidate}],
            }
        },
        replies={key: [test_input]},
    )
    dataset = dataset.augment(n=1, seed=_stable_seed(seed_key, seed_offset))
    dataset = dataset.cut_to_len(
        formatter=formatter,
        name="input",
        max_len=max_seq_length - max_new_tokens,
    )
    rows = dataset.as_list(formatter)[:views]
    queries = [row["input"] for row in rows]
    answers = [row["reply"] for row in rows]
    scores = []
    for start in range(0, len(queries), 4):
        scores.extend(
            calc_scores(
                queries[start : start + 4],
                answers[start : start + 4],
                tokenizer,
                model,
            )
        )
    return float(np.mean(scores))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--archive",
        type=Path,
        action="append",
        default=None,
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC2_REVERSE_VERIFIER_20261101.json",
    )
    parser.add_argument("--top-k", type=int, default=6)
    parser.add_argument("--views", type=int, default=4)
    parser.add_argument("--keys", default=",".join(SELECTION_KEYS))
    args = parser.parse_args()
    selected_keys = [item.strip() for item in args.keys.split(",") if item.strip()]
    archives = args.archive or [
        ROOT / "research/vendor/nvarc-harness/runs/s0/cands_seed0.tar",
        ROOT / "research/vendor/nvarc-harness/runs/s1/cands_seed1.tar",
    ]

    os.environ.update(
        {
            "CUDA_VISIBLE_DEVICES": "0",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "TOKENIZERS_PARALLELISM": "false",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        }
    )
    import torch
    from unsloth import FastLanguageModel

    torch.set_default_device("cpu")
    model_dir = ROOT / "models" / "qwen3_4b_grids15_sft139"
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=str(model_dir),
        full_finetuning=False,
        load_in_4bit=False,
        local_files_only=True,
        use_gradient_checkpointing=False,
        max_seq_length=8192,
    )
    model = FastLanguageModel.for_inference(model)
    from arc_loader import QwenFormatter

    formatter = QwenFormatter(tokenizer=tokenizer)
    max_new_tokens = formatter.max_new_tokens()

    challenges = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_challenges.json").read_text()
    )
    solutions = json.loads(
        (ROOT / "input" / "arc-agi_evaluation_solutions.json").read_text()
    )
    candidate_sets = [_load_candidates(path) for path in archives]
    records = []
    started = time.time()
    for key in selected_keys:
        task_id, raw_index = key.rsplit("_", 1)
        index = int(raw_index)
        candidates = []
        seen = set()
        for candidate_set in candidate_sets:
            for grid in _top_candidates(candidate_set.get(key, {}), args.top_k):
                candidate_key = hashable(grid)
                if candidate_key in seen:
                    continue
                seen.add(candidate_key)
                candidates.append(grid)
        if not candidates:
            continue
        scores = [
            _score_reverse(
                challenges[task_id]["train"],
                grid.astype(int).tolist(),
                challenges[task_id]["test"][index]["input"],
                formatter=formatter,
                tokenizer=tokenizer,
                model=model,
                seed_key=key,
                seed_offset=0,
                views=args.views,
                max_seq_length=8192,
                max_new_tokens=max_new_tokens,
            )
            for grid in candidates
        ]
        truth = np.asarray(solutions[task_id][index], dtype=int)
        order = np.argsort(scores)
        truth_rank = next(
            (
                rank
                for rank, candidate_index in enumerate(order, 1)
                if np.array_equal(candidates[candidate_index], truth)
            ),
            None,
        )
        records.append(
            {
                "key": key,
                "candidate_count": len(candidates),
                "reverse_nll": {
                    str(i): float(score) for i, score in enumerate(scores)
                },
                "truth_candidate_indices": [
                    i
                    for i, grid in enumerate(candidates)
                    if np.array_equal(grid, truth)
                ],
                "truth_rank": truth_rank,
                "top1_reverse_correct": (
                    truth_rank == 1 if truth_rank is not None else False
                ),
            }
        )
        print(key, "candidates", len(candidates), "truth_rank", truth_rank, flush=True)

    report = {
        "schema_version": 1,
        "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mechanism": (
            "Reverse demonstrations, use each candidate as the query, and score "
            "the likelihood of reconstructing the test input with the base Qwen checkpoint."
        ),
        "archives": [str(path) for path in archives],
        "top_k_per_archive": args.top_k,
        "views": args.views,
        "keys": selected_keys,
        "records": records,
        "summary": {
            "outputs": len(records),
            "truth_present": sum(bool(row["truth_candidate_indices"]) for row in records),
            "truth_reverse_top1": sum(row["top1_reverse_correct"] for row in records),
            "elapsed_seconds": time.time() - started,
        },
        "claim_boundary": (
            "Public selection-miss diagnostic. No threshold is fitted and no "
            "candidate is promoted from this report."
        ),
    }
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
