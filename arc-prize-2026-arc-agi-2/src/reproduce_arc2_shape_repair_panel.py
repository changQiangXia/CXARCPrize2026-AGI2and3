"""Run one serial control or shape-repair arm for a fixed ARC2 task panel."""

from __future__ import annotations

import argparse
import json
import os
import queue
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from src.arc2_shape_repair_source import patch_solver_source  # noqa: E402
from src.reproduce_arc2_koushik_v1_local_single import (  # noqa: E402
    CONTROL_NOTEBOOK,
    DEFAULT_INPUT,
    DEFAULT_MODEL,
    TREATMENT_NOTEBOOK,
    _modules,
    _patch_finalizer,
    _patch_solver,
    _source,
)


DEFAULT_TASKS = (
    "13e47133",
    "271d71e2",
    "446ef5d2",
    "6e4f6532",
)
DEFAULT_ROOT = ROOT / "research" / "arc2_shape_repair_panel"


def prepare_arm(
    *,
    arm: str,
    tasks: list[str],
    work_dir: Path,
    model_dir: Path,
    input_dir: Path,
) -> dict:
    output_dir = work_dir / "inference_outputs"
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise RuntimeError(f"output directory is not empty: {output_dir}")

    control_modules = _modules(CONTROL_NOTEBOOK)
    for name in ("arc_loader.py", "arc_decoder.py", "starter.py"):
        (work_dir / name).write_text(
            control_modules[name],
            encoding="utf-8",
        )
    solver = _patch_solver(
        control_modules["arc_solver.py"],
        model_dir=model_dir,
        test_path=input_dir / "arc-agi_evaluation_challenges.json",
        output_dir=output_dir,
    )
    if arm == "shape_repair":
        solver = patch_solver_source(solver)
    compile(solver, str(work_dir / "arc_solver.py"), "exec")
    (work_dir / "arc_solver.py").write_text(solver, encoding="utf-8")
    shutil.copy2(
        ROOT / "src" / "arc2_shape_constraint.py",
        work_dir / "arc2_shape_constraint.py",
    )

    treatment_modules = _modules(TREATMENT_NOTEBOOK)
    for name in (
        "arc2_d4_tools.py",
        "candidate_solver.py",
        "astra_bridge.py",
    ):
        (work_dir / name).write_text(
            treatment_modules[name],
            encoding="utf-8",
        )
    return {
        "arm": arm,
        "tasks": tasks,
        "work_dir": str(work_dir),
        "output_dir": str(output_dir),
        "solver_sha256": __import__("hashlib").sha256(
            (work_dir / "arc_solver.py").read_bytes()
        ).hexdigest(),
    }


def run_worker(
    *,
    arm: str,
    tasks: list[str],
    minutes: int,
    work_dir: Path,
    model_dir: Path,
    input_dir: Path,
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
            "ARC_REPRO_OUT": str(work_dir / "inference_outputs"),
            "ARC_SHAPE_REPAIR": "1" if arm == "shape_repair" else "0",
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
    model_dir: Path,
    input_dir: Path,
) -> None:
    os.chdir(work_dir)
    sys.path.insert(0, str(work_dir))
    treatment_cells = json.loads(
        TREATMENT_NOTEBOOK.read_text(encoding="utf-8")
    )["cells"]
    finalizer = _patch_finalizer(
        _source(treatment_cells[10]),
        test_path=input_dir / "arc-agi_evaluation_challenges.json",
        solution_path=input_dir / "arc-agi_evaluation_solutions.json",
        output_dir=work_dir / "inference_outputs",
    )
    namespace = {"__name__": "arc2_shape_repair_finalizer"}
    exec(compile(finalizer, "<shape-repair-finalizer>", "exec"), namespace)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--arm",
        choices=("control", "shape_repair"),
        required=True,
    )
    parser.add_argument("--tasks", default=",".join(DEFAULT_TASKS))
    parser.add_argument("--minutes", type=int, default=45)
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=None,
    )
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    tasks = [item.strip() for item in args.tasks.split(",") if item.strip()]
    work_dir = (
        args.work_dir
        if args.work_dir is not None
        else DEFAULT_ROOT / args.arm
    ).resolve()
    model_dir = args.model_dir.resolve()
    input_dir = args.input_dir.resolve()
    manifest = prepare_arm(
        arm=args.arm,
        tasks=tasks,
        work_dir=work_dir,
        model_dir=model_dir,
        input_dir=input_dir,
    )
    print(json.dumps(manifest, indent=2), flush=True)
    if args.prepare_only:
        return
    run_worker(
        arm=args.arm,
        tasks=tasks,
        minutes=args.minutes,
        work_dir=work_dir,
        model_dir=model_dir,
        input_dir=input_dir,
    )
    finalize(
        work_dir=work_dir,
        model_dir=model_dir,
        input_dir=input_dir,
    )
    submission = json.loads(
        (work_dir / "submission.json").read_text(encoding="utf-8")
    )
    print(
        json.dumps(
            {
                "arm": args.arm,
                "tasks": tasks,
                "submission_tasks": len(submission),
                "candidate_files": len(
                    list((work_dir / "inference_outputs").iterdir())
                ),
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
