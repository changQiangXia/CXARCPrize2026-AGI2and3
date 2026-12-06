"""Build a staged-LOO candidate from the locally validated NVARC source."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.run_arc2_cached_control_adapter_panel import _enable_task_loo
from src.build_arc2_koushik_staged_loo_object_union_skip_candidate import (
    _lines,
    _sha,
    _source,
    _writefile_cell,
)


CONTROL_DIR = ROOT / "kaggle_kernels" / "candidate_nvarc_adaptive"
CONTROL_NOTEBOOK = CONTROL_DIR / "candidate_nvarc_adaptive.ipynb"
CONTROL_METADATA = CONTROL_DIR / "kernel-metadata.json"
LOO_SOURCE = ROOT / "src" / "arc2_task_loo_training.py"
OUTPUT_DIR = ROOT / "kaggle_kernels" / "candidate_arc2_nvarc_staged_loo"
NOTEBOOK_NAME = "candidate_arc2_nvarc_staged_loo.ipynb"
KERNEL_ID = "intoxicatinglips/arc2-nvarc-staged-loo"
KERNEL_TITLE = "ARC2 NVARC Staged LOO"


def _module_cell(notebook: dict[str, Any], name: str) -> tuple[int, dict]:
    indices = [
        index
        for index, cell in enumerate(notebook["cells"])
        if _source(cell).startswith(f"%%writefile {name}\n")
    ]
    if len(indices) != 1:
        raise RuntimeError(f"expected one {name} cell, found {len(indices)}")
    index = indices[0]
    return index, notebook["cells"][index]


def build_notebook() -> tuple[dict[str, Any], dict[str, bool]]:
    notebook = copy.deepcopy(
        json.loads(CONTROL_NOTEBOOK.read_text(encoding="utf-8"))
    )
    solver_index, solver_cell = _module_cell(notebook, "arc_solver.py")
    scheduler_index, scheduler_cell = _module_cell(notebook, "arc_sched.py")
    solver_body = _source(solver_cell).partition("\n")[2]
    scheduler_body = _source(scheduler_cell).partition("\n")[2]
    with tempfile.TemporaryDirectory(prefix="arc2-nvarc-staged-") as tmp:
        work = Path(tmp)
        (work / "arc_solver.py").write_text(solver_body, encoding="utf-8")
        (work / "arc_sched.py").write_text(scheduler_body, encoding="utf-8")
        _enable_task_loo(work)
        patched_solver = (work / "arc_solver.py").read_text(encoding="utf-8")
        patched_scheduler = (work / "arc_sched.py").read_text(encoding="utf-8")
    patched_scheduler = patched_scheduler.replace(
        'ARC_TASK_LOO_NO_TAIL", "1"',
        'ARC_TASK_LOO_NO_TAIL", "0"',
    )
    solver_defaults = (
        'os.environ.setdefault("ARC_TASK_LOO", "1")\n'
        'os.environ.setdefault("ARC_TASK_LOO_STAGED", "1")\n'
        'os.environ.setdefault("ARC_TASK_LOO_LR", "1e-5")\n'
        'os.environ.setdefault("ARC_TASK_LOO_NO_TAIL", "0")\n\n'
    )
    solver_marker = "logging.disable(logging.WARNING)\n"
    if patched_solver.count(solver_marker) != 1:
        raise RuntimeError("arc_solver logging marker not found")
    patched_solver = patched_solver.replace(
        solver_marker,
        solver_defaults + solver_marker,
        1,
    )
    staged_condition = (
        '        if (\n'
        '            os.getenv("ARC_TASK_LOO", "0") == "1"\n'
        '            and os.getenv("ARC_TASK_LOO_STAGED", "0") == "1"\n'
        '        ):\n'
    )
    if patched_solver.count(staged_condition) != 1:
        raise RuntimeError("staged LOO condition not found")
    patched_solver = patched_solver.replace(
        staged_condition,
        "        if True:\n",
        1,
    )
    compile(patched_solver, "arc_solver.py", "exec")
    compile(patched_scheduler, "arc_sched.py", "exec")
    solver_cell["source"] = _lines(
        "%%writefile arc_solver.py\n" + patched_solver
    )
    scheduler_cell["source"] = _lines(
        "%%writefile arc_sched.py\n" + patched_scheduler
    )
    _, starter_cell = _module_cell(notebook, "starter.py")
    starter_body = _source(starter_cell).partition("\n")[2]
    starter_defaults = (
        'os.environ.setdefault("ARC_TASK_LOO", "1")\n'
        'os.environ.setdefault("ARC_TASK_LOO_STAGED", "1")\n'
        'os.environ.setdefault("ARC_TASK_LOO_LR", "1e-5")\n'
        'os.environ.setdefault("ARC_TASK_LOO_NO_TAIL", "0")\n\n'
    )
    marker = "N_WORKERS = int(os.getenv(\"ARC_N_WORKERS\", \"4\"))\n"
    if starter_body.count(marker) != 1:
        raise RuntimeError("starter worker marker not found")
    starter_body = starter_body.replace(
        marker,
        starter_defaults + marker,
        1,
    )
    compile(starter_body, "starter.py", "exec")
    starter_cell["source"] = _lines("%%writefile starter.py\n" + starter_body)
    helper = LOO_SOURCE.read_text(encoding="utf-8")
    compile(helper, "arc2_task_loo_training.py", "exec")
    notebook["cells"].insert(
        solver_index,
        _writefile_cell("arc2_task_loo_training.py", helper),
    )
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
    joined = "\n".join(_source(cell) for cell in notebook["cells"])
    checks = {
        "control_notebook_present": CONTROL_NOTEBOOK.is_file(),
        "loo_module_present": (
            joined.count("%%writefile arc2_task_loo_training.py\n") == 1
        ),
        "loo_import_present": (
            "from arc2_task_loo_training import (" in patched_solver
        ),
        "staged_after_base_train": (
            patched_solver.index("stats = trainer.train()")
            < patched_solver.index("loo_stats = loo_trainer.train()")
        ),
        "base_ttt_preserved": (
            'train_ds = puzzle_ds.augment(' in patched_solver
            and "loo_stats = loo_trainer.train()" in patched_solver
        ),
        "stable_seed_present": (
            "def stable_seed(" in patched_solver
            and "stable_seed(bk)" in patched_solver
        ),
        "tail_default_enabled": (
            'ARC_TASK_LOO_NO_TAIL", "0"' in patched_scheduler
        ),
        "attempt1_guard_preserved": (
            "attempt_1" in joined
            and "run_rank_fusion_selection_algo" in joined
        ),
        "scheduler_present": "class Pacer" in patched_scheduler,
        "starter_enables_staged_defaults": (
            'ARC_TASK_LOO_STAGED", "1"' in starter_body
        ),
        "solver_enables_staged_defaults": (
            'ARC_TASK_LOO_STAGED", "1"' in patched_solver
        ),
        "staged_condition_unconditional": (
            "        if True:\n"
            "            loo_ds = build_task_loo_dataset("
            in patched_solver
        ),
    }
    if not all(checks.values()):
        raise RuntimeError(f"NVARC staged build failed: {checks}")
    return notebook, checks


def build_metadata() -> dict[str, Any]:
    metadata = json.loads(CONTROL_METADATA.read_text(encoding="utf-8"))
    metadata.update(
        {
            "id": KERNEL_ID,
            "title": KERNEL_TITLE,
            "code_file": NOTEBOOK_NAME,
            "is_private": True,
        }
    )
    return metadata


def build(
    output_dir: Path = OUTPUT_DIR,
    *,
    force: bool = False,
) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    paths = {
        "notebook": output_dir / NOTEBOOK_NAME,
        "metadata": output_dir / "kernel-metadata.json",
        "readme": output_dir / "README.md",
        "manifest": output_dir / "candidate_manifest.json",
    }
    if not force and any(path.exists() for path in paths.values()):
        raise RuntimeError(f"output already exists: {output_dir}")
    notebook, checks = build_notebook()
    metadata = build_metadata()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths["notebook"].write_text(
        json.dumps(notebook, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    paths["metadata"].write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    paths["readme"].write_text(
        "# ARC2 NVARC Staged LOO\n\n"
        f"- Kernel: `{KERNEL_ID}`\n"
        f"- Control: `{CONTROL_DIR.name}`\n"
        "- Ordinary per-task TTT then 24 LOO continuation rows\n"
        "- Stable CRC32 scoring augmentation seed retained\n"
        "- Pacer tail remains enabled unless `ARC_TASK_LOO_NO_TAIL=1`\n"
        "- Remote authorization: NOT GRANTED\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candidate": str(output_dir),
        "kernel_id": KERNEL_ID,
        "kernel_title": KERNEL_TITLE,
        "control": {
            "path": str(CONTROL_DIR),
            "notebook_sha256": _sha(CONTROL_NOTEBOOK),
            "metadata_sha256": _sha(CONTROL_METADATA),
        },
        "mechanism": {
            "base_ttt_steps": 128,
            "loo_steps": 24,
            "loo_augment_per_holdout": 1,
            "loo_learning_rate": 1e-5,
            "stable_scoring_seed": True,
            "attempt1_frozen": True,
        },
        "construction_checks": checks,
        "authorization": {
            "kernel_push_authorized": False,
            "remote_dev_authorized": False,
            "competition_submission_authorized": False,
        },
        "files": {
            "notebook": {
                "path": str(paths["notebook"]),
                "sha256": _sha(paths["notebook"]),
                "bytes": paths["notebook"].stat().st_size,
            },
            "metadata": {
                "path": str(paths["metadata"]),
                "sha256": _sha(paths["metadata"]),
                "bytes": paths["metadata"].stat().st_size,
            },
            "readme": {
                "path": str(paths["readme"]),
                "sha256": _sha(paths["readme"]),
                "bytes": paths["readme"].stat().st_size,
            },
        },
        "claim_boundary": (
            "This candidate binds the staged screen to the exact NVARC source "
            "used for local validation. Exact-score improvement is not claimed "
            "until the matched local and remote panels pass."
        ),
    }
    paths["manifest"].write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest["files"]["manifest"] = {
        "path": str(paths["manifest"]),
        "sha256": _sha(paths["manifest"]),
        "bytes": paths["manifest"].stat().st_size,
    }
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args.output_dir, force=args.force), indent=2))


if __name__ == "__main__":
    main()
