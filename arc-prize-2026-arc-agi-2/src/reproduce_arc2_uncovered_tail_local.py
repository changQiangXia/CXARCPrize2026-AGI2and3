"""Run the uncovered-output tail pass locally with one serial worker."""

from __future__ import annotations

import argparse
import json
import os
import queue
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.reproduce_arc2_koushik_v1_local_single import (
    DEFAULT_MODEL,
    _modules,
    _patch_solver,
)


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_uncovered_tail"
    / "candidate_arc2_koushik_v1_uncovered_tail.ipynb"
)
DEFAULT_INPUT = ROOT / "input"
DEFAULT_WORK = ROOT / "research" / "local_uncovered_tail"
DEFAULT_TASKS = (
    "13e47133",
    "271d71e2",
    "291dc1e1",
    "446ef5d2",
    "5dbc8537",
    "6e4f6532",
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC2_UNCOVERED_TAIL_LOCAL_RUN_20261031.json"
)
SEEDS = {
    "ARC_TRAIN_SEED": "31",
    "ARC_LORA_SEED": "211",
    "ARC_EVAL_SEED": "47",
    "ARC_SCORE_SEED": "31047",
}


def _prepare_work(
    work_dir: Path,
    model_dir: Path,
    input_dir: Path,
) -> Path:
    output_dir = work_dir / "inference_outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    modules = _modules(CANDIDATE_NOTEBOOK)
    for name in (
        "arc_loader.py",
        "arc_decoder.py",
        "starter.py",
        "arc2_d4_tools.py",
        "candidate_solver.py",
        "astra_bridge.py",
    ):
        (work_dir / name).write_text(modules[name], encoding="utf-8")
    test_path = input_dir / "arc-agi_evaluation_challenges.json"
    solver = _patch_solver(
        modules["arc_solver.py"],
        model_dir=model_dir,
        test_path=test_path,
        output_dir=output_dir,
    )
    (work_dir / "arc_solver.py").write_text(solver, encoding="utf-8")
    return output_dir


def _audit_outputs(
    output_dir: Path,
    tasks: list[str],
    solutions: dict[str, list[list[list[int]]]],
    *,
    task_units_before: dict[str, float],
) -> dict[str, Any]:
    from arc_decoder import ArcDecoder

    decoder = ArcDecoder(None, 2)
    decoder.load_decoded_results(str(output_dir))
    selected = decoder.run_selection_algo()
    details = {}
    solved = []
    for task in tasks:
        task_detail = []
        for index, truth in enumerate(solutions[task]):
            output_key = f"{task}_{index}"
            samples = decoder.decoded_results.get(output_key, {})
            ranked = decoder_rank(decoder, samples)
            weight = 1.0 / len(solutions[task])
            truth_rank = next(
                (
                    rank
                    for rank, (_, grid) in enumerate(ranked, start=1)
                    if np.array_equal(grid, np.asarray(truth))
                ),
                None,
            )
            top2 = selected.get(output_key, [])[:2]
            solved_here = any(
                np.array_equal(grid, np.asarray(truth)) for grid in top2
            )
            if solved_here:
                solved.append(output_key)
            task_detail.append(
                {
                    "output_key": output_key,
                    "candidate_groups": len(ranked),
                    "truth_rank": truth_rank,
                    "top2_solved": solved_here,
                    "weight": weight,
                    "expected_gain": weight if solved_here else 0.0,
                }
            )
        details[task] = task_detail
    previous_units = sum(task_units_before.get(task, 0.0) for task in tasks)
    selected_units = previous_units + sum(
        row["expected_gain"]
        for rows in details.values()
        for row in rows
    )
    return {
        "previous_task_units": previous_units,
        "selected_task_units": selected_units,
        "delta_task_units": selected_units - previous_units,
        "solved_outputs": solved,
        "details": details,
    }


def decoder_rank(decoder, samples: dict[str, dict]):
    from arc_decoder import getter_kgmon

    if not samples:
        return []
    grouped = {}
    for sample in samples.values():
        key = tuple(map(tuple, sample["solution"]))
        grouped.setdefault(
            key,
            {"solution": sample["solution"], "guesses": []},
        )["guesses"].append(sample)
    ranked = [
            (getter_kgmon(group["guesses"]), group["solution"])
        for group in grouped.values()
    ]
    return sorted(
        ranked,
        key=lambda item: (
            -float(item[0]),
            tuple(map(tuple, item[1])),
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", default=",".join(DEFAULT_TASKS))
    parser.add_argument("--minutes", type=int, default=90)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--load-only", action="store_true")
    parser.add_argument("--audit-existing", action="store_true")
    args = parser.parse_args()

    tasks = [item.strip() for item in args.tasks.split(",") if item.strip()]
    model_dir = args.model_dir.expanduser().resolve()
    input_dir = args.input_dir.expanduser().resolve()
    work_dir = args.work_dir.expanduser().resolve()
    output_dir = _prepare_work(work_dir, model_dir, input_dir)
    os.chdir(work_dir)
    sys.path.insert(0, str(work_dir))
    os.environ.update(
        {
            "CUDA_VISIBLE_DEVICES": "0",
            "ARC_REPRO_MODEL": str(model_dir),
            "ARC_REPRO_TEST": str(
                input_dir / "arc-agi_evaluation_challenges.json"
            ),
            "ARC_REPRO_OUT": str(output_dir),
            "ARC_OUTPUT_SUFFIX": ".p3",
            **SEEDS,
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "UNSLOTH_DISABLE_STATISTICS": "1",
            "OMP_NUM_THREADS": "12",
        }
    )
    os.environ.pop("KAGGLE_IS_COMPETITION_RERUN", None)

    task_queue = queue.Queue()
    for task in tasks:
        task_queue.put(task)
    task_queue.put(None)
    started = time.time()
    if not args.audit_existing:
        import torch

        torch.set_default_device("cpu")
        from arc_solver import worker
    if not args.load_only and not args.audit_existing:
        worker(
            0,
            task_queue,
            started + args.minutes * 60,
        )

    solutions = json.loads(
        (input_dir / "arc-agi_evaluation_solutions.json").read_text()
    )
    evaluation = _audit_outputs(
        output_dir,
        tasks,
        solutions,
        task_units_before={task: 0.0 for task in tasks},
    )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "tasks": tasks,
        "minutes": args.minutes,
        "model_dir": str(model_dir),
        "output_dir": str(output_dir),
        "seeds": SEEDS,
        "elapsed_seconds": time.time() - started,
        "evaluation": evaluation,
        "claim_boundary": (
            "Public evaluation tail-only run. Labels grade the result after "
            "decoding and were unavailable to the solver."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "elapsed_seconds": report["elapsed_seconds"],
                "solved_outputs": evaluation["solved_outputs"],
                "delta_task_units": evaluation["delta_task_units"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
