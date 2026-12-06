"""Materialize and run a candidate notebook on a local ARC2 panel.

This runner is intentionally narrow: it extracts only ``%%writefile`` module
cells from the candidate notebook, adds local path/queue shims, and runs the
candidate's own staged solver. It does not call Kaggle.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_NOTEBOOK = (
    ROOT
    / "kaggle_kernels"
    / "candidate_arc2_koushik_staged_loo_stable_seed_object_union_skip"
    / "candidate_arc2_koushik_staged_loo_stable_seed_object_union_skip.ipynb"
)
DEFAULT_PANEL = ROOT / "research" / "arc2_staged_loo_gain_preserve4"
DEFAULT_RUN = ROOT / "research" / "arc2_candidate_stable_seed_panel"


def _source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


def _materialize(notebook_path: Path, work: Path) -> None:
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    work.mkdir(parents=True, exist_ok=False)
    written = 0
    for cell in notebook["cells"]:
        source = _source(cell)
        if not source.startswith("%%writefile "):
            continue
        header, body = source.split("\n", 1)
        name = header.split(maxsplit=1)[1].strip()
        if not name or "/" in name or "\\" in name:
            raise ValueError(f"invalid embedded module name: {name}")
        (work / name).write_text(body, encoding="utf-8")
        written += 1
    if not (work / "arc_solver.py").is_file():
        raise FileNotFoundError(work / "arc_solver.py")
    if not (work / "starter.py").is_file():
        raise FileNotFoundError(work / "starter.py")
    print(f"[materialize] wrote {written} embedded modules")


def _replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, found {count}")
    return text.replace(old, new, 1)


def patch_for_local(work: Path) -> None:
    solver_path = work / "arc_solver.py"
    solver = solver_path.read_text(encoding="utf-8")
    resolver_anchor = '''def resolve_model_dir():
    """Resolve the attached Qwen grids15 model across Kaggle mount layouts."""
    candidates = [
'''
    resolver_replacement = '''def resolve_model_dir():
    """Resolve the attached Qwen grids15 model across Kaggle mount layouts."""
    local_model = os.getenv("ARC_MODEL_PATH", "")
    if local_model and os.path.isfile(os.path.join(local_model, "config.json")):
        return local_model
    candidates = [
'''
    if (
        'ARC_MODEL_PATH' not in solver
        and resolver_anchor in solver
    ):
        solver = _replace_once(
            solver,
            resolver_anchor,
            resolver_replacement,
            "model resolver",
        )
    if 'FastLanguageModel.from_pretrained(' in solver and 'ARC_MODEL_PATH' not in solver:
        old_model = (
            'model_name="/kaggle/input/models/konstantinboyko/'
            'qwen3-4b-bfloat16-v02-01-01/transformers/default/1" '
            'if is_kaggle \\\n'
            '            else "/kaggle/input/'
            'qwen3_4b_grids15_sft139-transformers-bfloat16-v1"'
        )
        new_model = (
            'model_name=os.getenv("ARC_MODEL_PATH", '
            + json.dumps(
                str(
                    ROOT
                    / "models"
                    / "qwen3_4b_grids15_sft139"
                )
            )
            + ')'
        )
        if old_model in solver:
            solver = _replace_once(
                solver,
                old_model,
                new_model,
                "direct model path",
            )
        else:
            raise RuntimeError(
                "solver has a model path but no recognized local patch anchor"
            )
    if 'ARC_OUT_DIR' not in solver:
        solver = _replace_once(
            solver,
            '    dir_outputs = "/kaggle/inference_outputs"\n',
            '    dir_outputs = os.getenv("ARC_OUT_DIR", "/kaggle/inference_outputs")\n',
            "output directory",
        )
    old_test_path = '''    if rerun_mode:
        test_path = "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/arc-agi_test_challenges.json"
    else:
        test_path = "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/arc-agi_evaluation_challenges.json"
'''
    if old_test_path in solver:
        solver = _replace_once(
            solver,
            old_test_path,
            '''    test_default = (
        "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/"
        "arc-agi_test_challenges.json"
        if rerun_mode
        else "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/"
        "arc-agi_evaluation_challenges.json"
    )
    test_path = os.getenv("ARC_TEST_PATH", test_default)
''',
            "test path",
        )
    else:
        direct_test_anchor = (
            'if rerun_mode:\n'
            '        test_path = "/kaggle/input/competitions/'
            'arc-prize-2026-arc-agi-2/arc-agi_test_challenges.json"\n'
            '    else:\n'
            '        test_path = "/kaggle/input/competitions/'
            'arc-prize-2026-arc-agi-2/arc-agi_evaluation_challenges.json"\n'
        )
        if direct_test_anchor in solver:
            solver = _replace_once(
                solver,
                direct_test_anchor,
                'test_path = os.getenv("ARC_TEST_PATH", '
                '"/kaggle/input/competitions/'
                'arc-prize-2026-arc-agi-2/arc-agi_evaluation_challenges.json")\n',
                "direct test path",
            )
    solver_path.write_text(solver, encoding="utf-8")
    compile(solver, str(solver_path), "exec")

    starter_path = work / "starter.py"
    starter = starter_path.read_text(encoding="utf-8")
    old_starter_test = '''    if rerun_mode:
        test_path = "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/arc-agi_test_challenges.json"
    else:
        test_path = "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/arc-agi_evaluation_challenges.json"
'''
    if old_starter_test in starter:
        starter = _replace_once(
            starter,
            old_starter_test,
            '''    test_default = (
        "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/"
        "arc-agi_test_challenges.json"
        if rerun_mode
        else "/kaggle/input/competitions/arc-prize-2026-arc-agi-2/"
        "arc-agi_evaluation_challenges.json"
    )
    test_path = os.getenv("ARC_TEST_PATH", test_default)
''',
            "starter test path",
        )
    else:
        direct_starter_test = (
            '    test_path = os.path.join(root, '
            '"arc-agi_test_challenges.json" if rerun_mode else '
            '"arc-agi_evaluation_challenges.json")\n'
        )
        if direct_starter_test in starter:
            starter = _replace_once(
                starter,
                direct_starter_test,
                '    test_path = os.getenv("ARC_TEST_PATH", '
                'os.path.join(root, "arc-agi_test_challenges.json" '
                'if rerun_mode else "arc-agi_evaluation_challenges.json"))\n',
                "direct starter test path",
            )
    queue_start = starter.find("    for key in sorted(data.keys()):")
    spawn_line = "    mp.spawn(local_worker, args=(queue, args.end_time), nprocs=4)"
    queue_end = starter.find(spawn_line, queue_start)
    if queue_start >= 0 and queue_end >= 0:
        queue_end += len(spawn_line)
        queue_block = '''    commit_tasks = os.getenv("ARC_COMMIT_TASKS", "").split(",")
    selected = set(task for task in commit_tasks if task)
    for key in sorted(data.keys()):
        if key in skipped:
            continue
        if selected and key not in selected:
            continue
        queue.put(key)
    workers = int(os.getenv("ARC_N_WORKERS", "1"))
    for _ in range(workers):
        queue.put(None)
    mp.spawn(local_worker, args=(queue, args.end_time), nprocs=workers)'''
        starter = starter[:queue_start] + queue_block + starter[queue_end:]
    starter = starter.replace(
        'while not os.path.exists(f"/kaggle/worker{rank-1}"):',
        'while not os.path.exists(os.path.join(os.getenv("ARC_FLAG_DIR", "/kaggle"), f"worker{rank-1}")):',
    )
    starter = starter.replace(
        'with open(f"/kaggle/worker{rank}", "w") as f:',
        'with open(os.path.join(os.getenv("ARC_FLAG_DIR", "/kaggle"), f"worker{rank}"), "w") as f:',
    )
    if 'ARC_TEST_PATH' not in starter:
        with_open = "    with open(test_path"
        starter = _replace_once(
            starter,
            with_open,
            '    test_path = os.getenv("ARC_TEST_PATH", test_path)\n'
            + with_open,
            "environment test path",
        )
    if 'marker_dir = os.path.join("/kaggle/working", "v16_markers"' in starter:
        starter = _replace_once(
            starter,
            'marker_dir = os.path.join("/kaggle/working", "v16_markers", os.environ.get("ARC_RUN_TAG", "A"))',
            'marker_dir = os.environ.get("ARC_FLAG_DIR", os.path.join("/kaggle/working", "v16_markers", os.environ.get("ARC_RUN_TAG", "A")))',
            "marker directory",
        )
    starter_path.write_text(starter, encoding="utf-8")
    compile(starter, str(starter_path), "exec")


def run(
    *,
    notebook: Path,
    panel: Path,
    run_root: Path,
    minutes: int,
    workers: int,
    allow_tail: bool = False,
    tasks_override: tuple[str, ...] = (),
) -> dict:
    if run_root.exists():
        raise SystemExit(f"run root already exists: {run_root}")
    work = run_root / "work"
    _materialize(notebook, work)
    patch_for_local(work)
    manifest = json.loads(
        (panel / "panel_manifest.json").read_text(encoding="utf-8")
    )
    tasks = manifest["tasks"]
    if tasks_override:
        unknown = set(tasks_override) - set(tasks)
        if unknown:
            raise ValueError(f"tasks not in panel: {sorted(unknown)}")
        tasks = list(tasks_override)
    output_dir = run_root / "treatment_outputs"
    output_dir.mkdir()
    flags = run_root / "flags"
    flags.mkdir()
    env = dict(os.environ)
    env.update(
        {
            "ARC_N_WORKERS": str(workers),
            "ARC_COMMIT_TASKS": ",".join(tasks),
            "ARC_TEST_PATH": str(panel / "challenges.json"),
            "ARC_DEBUG_KEYS": ",".join(tasks),
            "ARC_MODEL_PATH": str(ROOT / "models" / "qwen3_4b_grids15_sft139"),
            "ARC_OUT_DIR": str(output_dir),
            "ARC_TELEMETRY": str(run_root / "treatment_telemetry.jsonl"),
            "ARC_FLAG_DIR": str(flags),
            "ARC_BENCH": "0",
            "ARC_TASK_LOO": "1",
            "ARC_TASK_LOO_STAGED": "1",
            "ARC_TASK_LOO_LR": "1e-5",
            "ARC_TASK_LOO_NO_TAIL": "0" if allow_tail else "1",
            "OMP_NUM_THREADS": "12",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1",
            "UNSLOTH_DISABLE_STATISTICS": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "PYTHONHASHSEED": "0",
        }
    )
    env.pop("KAGGLE_IS_COMPETITION_RERUN", None)
    started = time.time()
    result = subprocess.run(
        [
            sys.executable,
            str(work / "starter.py"),
            "--end-time",
            str(started + minutes * 60),
        ],
        cwd=work,
        env=env,
        check=False,
    )
    return {
        "returncode": result.returncode,
        "elapsed_seconds": time.time() - started,
        "outputs": str(output_dir),
        "tasks": tasks,
        "notebook": str(notebook),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--notebook", type=Path, default=DEFAULT_NOTEBOOK)
    parser.add_argument("--panel-root", type=Path, default=DEFAULT_PANEL)
    parser.add_argument("--run-root", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--minutes", type=int, default=60)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--allow-tail", action="store_true")
    parser.add_argument("--tasks", default="")
    args = parser.parse_args()
    print(
        json.dumps(
            run(
                notebook=args.notebook.resolve(),
                panel=args.panel_root.resolve(),
                run_root=args.run_root.resolve(),
                minutes=args.minutes,
                workers=args.workers,
                allow_tail=args.allow_tail,
                tasks_override=tuple(
                    task for task in args.tasks.split(",") if task
                ),
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
