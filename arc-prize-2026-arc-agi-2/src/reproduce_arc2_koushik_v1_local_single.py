"""Run Koushik v1 dev tasks locally, serially, then execute the Astra finalizer."""

from __future__ import annotations

import argparse
import json
import os
import queue
import sys
import time
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CONTROL_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_exact"
    / "candidate_arc2_koushik_v1_exact.ipynb"
)
TREATMENT_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "candidate_arc2_koushik_v1_astra_expert.ipynb"
)
DEFAULT_MODEL = ROOT / "models" / "qwen3_4b_grids15_sft139"
DEFAULT_INPUT = ROOT / "input"
DEFAULT_WORK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_v1_astra_expert"
    / "local_work"
)


def _source(cell: dict[str, Any]) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _modules(notebook: Path) -> dict[str, str]:
    payload = json.loads(notebook.read_text(encoding="utf-8"))
    output = {}
    for cell in payload["cells"]:
        text = _source(cell)
        if not text.startswith("%%writefile "):
            continue
        header, _, body = text.partition("\n")
        output[header.split(maxsplit=1)[1].strip()] = body
    return output


def _patch_solver(
    source: str,
    *,
    model_dir: Path,
    test_path: Path,
    output_dir: Path,
) -> str:
    hardcoded_model = (
        'model_name="/kaggle/input/qwen3_4b_grids15_sft139/'
        'transformers/bfloat16/1",'
    )
    resolved_model = "model_name=resolve_model_dir(),"
    if source.count(hardcoded_model) == 1:
        source = source.replace(
            hardcoded_model,
            'model_name=os.environ["ARC_REPRO_MODEL"],',
            1,
        )
    elif source.count(resolved_model) == 1:
        source = source.replace(
            resolved_model,
            'model_name=os.environ["ARC_REPRO_MODEL"],',
            1,
        )
    else:
        raise RuntimeError("cannot locate Koushik model path")
    non_rerun = (
        '        test_path = "/kaggle/input/competitions/'
        'arc-prize-2026-arc-agi-2/arc-agi_evaluation_challenges.json"'
    )
    if source.count(non_rerun) != 1:
        raise RuntimeError("cannot locate Koushik test path")
    source = source.replace(
        non_rerun,
        '        test_path = os.environ["ARC_REPRO_TEST"]',
        1,
    )
    hardcoded_output = '    dir_outputs = "/kaggle/inference_outputs"'
    if source.count(hardcoded_output) != 1:
        raise RuntimeError("cannot locate Koushik output path")
    source = source.replace(
        hardcoded_output,
        '    dir_outputs = os.environ["ARC_REPRO_OUT"]',
        1,
    )
    return source


def _patch_finalizer(
    source: str,
    *,
    test_path: Path,
    solution_path: Path,
    output_dir: Path,
) -> str:
    replacements = {
        (
            '"/kaggle/input/competitions/arc-prize-2026-arc-agi-2/'
            'arc-agi_evaluation_challenges.json"'
        ): json.dumps(str(test_path)),
        (
            '"/kaggle/input/competitions/arc-prize-2026-arc-agi-2/'
            'arc-agi_evaluation_solutions.json"'
        ): json.dumps(str(solution_path)),
        '"/kaggle/inference_outputs"': json.dumps(str(output_dir)),
    }
    for old, new in replacements.items():
        if source.count(old) != 1:
            raise RuntimeError(f"cannot locate finalizer path: {old}")
        source = source.replace(old, new, 1)
    return source


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", default="0934a4d8")
    parser.add_argument("--tasks", default=None)
    parser.add_argument("--minutes", type=int, default=30)
    parser.add_argument("--load-only", action="store_true")
    parser.add_argument("--finalizer-only", action="store_true")
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK)
    parser.add_argument(
        "--challenge",
        type=Path,
        default=None,
        help="challenge JSON; defaults to input-dir evaluation challenges",
    )
    parser.add_argument(
        "--solution",
        type=Path,
        default=None,
        help="solution JSON; defaults to input-dir evaluation solutions",
    )
    args = parser.parse_args()

    model_dir = args.model_dir.expanduser().resolve()
    input_dir = args.input_dir.expanduser().resolve()
    work_dir = args.work_dir.expanduser().resolve()
    output_dir = work_dir / "inference_outputs"
    test_path = (
        args.challenge.expanduser().resolve()
        if args.challenge is not None
        else input_dir / "arc-agi_evaluation_challenges.json"
    )
    solution_path = (
        args.solution.expanduser().resolve()
        if args.solution is not None
        else input_dir / "arc-agi_evaluation_solutions.json"
    )
    for required in (
        model_dir / "config.json",
        test_path,
        solution_path,
    ):
        if not required.exists():
            raise SystemExit(f"missing required input: {required}")
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    control_modules = _modules(CONTROL_NOTEBOOK)
    for name in ("arc_loader.py", "arc_decoder.py", "starter.py"):
        (work_dir / name).write_text(control_modules[name], encoding="utf-8")
    solver_source = _patch_solver(
        control_modules["arc_solver.py"],
        model_dir=model_dir,
        test_path=test_path,
        output_dir=output_dir,
    )
    (work_dir / "arc_solver.py").write_text(solver_source, encoding="utf-8")

    os.chdir(work_dir)
    sys.path.insert(0, str(work_dir))
    os.environ.update(
        {
            "CUDA_VISIBLE_DEVICES": "0",
            "ARC_REPRO_MODEL": str(model_dir),
            "ARC_REPRO_TEST": str(test_path),
            "ARC_REPRO_OUT": str(output_dir),
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "UNSLOTH_DISABLE_STATISTICS": "1",
            "OMP_NUM_THREADS": "12",
        }
    )
    os.environ.pop("KAGGLE_IS_COMPETITION_RERUN", None)

    if not args.finalizer_only:
        import torch

        torch.set_default_device("cpu")
        from arc_solver import worker

        tasks = (
            [item.strip() for item in args.tasks.split(",") if item.strip()]
            if args.tasks
            else [args.task]
        )
        task_queue = queue.Queue()
        for task in tasks:
            task_queue.put(task)
        task_queue.put(None)
        end_time = time.time() + args.minutes * 60
        print(
            json.dumps(
                {
                    "tasks": tasks,
                    "minutes": args.minutes,
                    "model": str(model_dir),
                    "output": str(output_dir),
                }
            ),
            flush=True,
        )
        worker(0, task_queue, end_time)

        if args.load_only:
            print("load-only smoke complete", flush=True)
            return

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
    treatment_cells = json.loads(
        TREATMENT_NOTEBOOK.read_text(encoding="utf-8")
    )["cells"]
    finalizer = _patch_finalizer(
        _source(treatment_cells[10]),
        test_path=test_path,
        solution_path=solution_path,
        output_dir=output_dir,
    )
    namespace = {
        "__name__": "arc2_koushik_v1_local_finalizer",
    }
    exec(compile(finalizer, "<local-finalizer>", "exec"), namespace)


if __name__ == "__main__":
    main()
