"""Run the Koushik+Astra stable scoring-seed candidate locally, serially."""

from __future__ import annotations

import argparse
import json
import os
import queue
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from src.reproduce_arc2_koushik_v1_local_single import (  # noqa: E402
    DEFAULT_INPUT,
    DEFAULT_MODEL,
    _modules,
    _patch_finalizer,
    _patch_solver,
    _source,
)


NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_stable_seed"
    / "candidate_arc2_koushik_v1_astra_stable_seed.ipynb"
)
DEFAULT_WORK = ROOT / "research" / "arc2_koushik_stable_seed_local"
DEFAULT_TASKS = ("0934a4d8", "36a08778", "981571dc", "aa4ec2a5")


def prepare(
    *,
    work_dir: Path,
    model_dir: Path,
    input_dir: Path,
) -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir = work_dir / "inference_outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    modules = _modules(NOTEBOOK)
    for name in ("arc_loader.py", "arc_decoder.py", "starter.py"):
        (work_dir / name).write_text(modules[name], encoding="utf-8")
    solver = _patch_solver(
        modules["arc_solver.py"],
        model_dir=model_dir,
        test_path=input_dir / "arc-agi_evaluation_challenges.json",
        output_dir=output_dir,
    )
    compile(solver, str(work_dir / "arc_solver.py"), "exec")
    (work_dir / "arc_solver.py").write_text(solver, encoding="utf-8")
    for name in ("arc2_d4_tools.py", "candidate_solver.py", "astra_bridge.py"):
        (work_dir / name).write_text(modules[name], encoding="utf-8")
    return output_dir


def run(
    *,
    work_dir: Path,
    output_dir: Path,
    model_dir: Path,
    input_dir: Path,
    tasks: list[str],
    minutes: int,
) -> None:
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
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "UNSLOTH_DISABLE_STATISTICS": "1",
            "OMP_NUM_THREADS": "12",
        }
    )
    os.environ.pop("KAGGLE_IS_COMPETITION_RERUN", None)
    import torch

    torch.set_default_device("cpu")
    from arc_solver import worker

    task_queue = queue.Queue()
    for task in tasks:
        task_queue.put(task)
    task_queue.put(None)
    worker(0, task_queue, time.time() + minutes * 60)


def finalize(
    *,
    work_dir: Path,
    input_dir: Path,
) -> None:
    os.chdir(work_dir)
    sys.path.insert(0, str(work_dir))
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    finalizer = _patch_finalizer(
        _source(notebook["cells"][10]),
        test_path=input_dir / "arc-agi_evaluation_challenges.json",
        solution_path=input_dir / "arc-agi_evaluation_solutions.json",
        output_dir=work_dir / "inference_outputs",
    )
    exec(
        compile(finalizer, "<stable-seed-finalizer>", "exec"),
        {"__name__": "stable_seed_finalizer"},
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", default=",".join(DEFAULT_TASKS))
    parser.add_argument("--minutes", type=int, default=30)
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    tasks = [item.strip() for item in args.tasks.split(",") if item.strip()]
    work_dir = args.work_dir.resolve()
    model_dir = args.model_dir.resolve()
    input_dir = args.input_dir.resolve()
    output_dir = prepare(
        work_dir=work_dir,
        model_dir=model_dir,
        input_dir=input_dir,
    )
    print(
        json.dumps(
            {
                "notebook": str(NOTEBOOK),
                "work_dir": str(work_dir),
                "output_dir": str(output_dir),
                "tasks": tasks,
            },
            indent=2,
        ),
        flush=True,
    )
    if args.prepare_only:
        return
    run(
        work_dir=work_dir,
        output_dir=output_dir,
        model_dir=model_dir,
        input_dir=input_dir,
        tasks=tasks,
        minutes=args.minutes,
    )
    finalize(work_dir=work_dir, input_dir=input_dir)
    print("stable-seed local run complete", flush=True)


if __name__ == "__main__":
    main()
