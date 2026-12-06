"""Tests for cached-control adapter and task-LOO panel preparation."""

from __future__ import annotations

import shutil
from pathlib import Path

from src.run_arc2_cached_control_adapter_panel import _enable_task_loo


ROOT = Path(__file__).resolve().parents[1]
SOLVER = (
    ROOT
    / "kaggle_kernels"
    / "candidate_nvarc_adaptive"
    / "local_work"
    / "arc_solver.py"
)
SCHEDULER = SOLVER.with_name("arc_sched.py")


def test_task_loo_patch_is_syntax_valid_and_adds_rows(tmp_path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    shutil.copy2(SOLVER, work / "arc_solver.py")
    shutil.copy2(SCHEDULER, work / "arc_sched.py")

    _enable_task_loo(work)

    patched = (work / "arc_solver.py").read_text(encoding="utf-8")
    assert "from arc2_task_loo_training import (" in patched
    assert 'os.getenv("ARC_TASK_LOO", "0") == "1"' in patched
    assert "append_task_loo_rows(" in patched
    assert (work / "arc2_task_loo_training.py").is_file()
    compile(patched, str(work / "arc_solver.py"), "exec")


def test_task_loo_patch_adds_mixed_and_staged_training_branches(
    tmp_path,
) -> None:
    work = tmp_path / "work"
    work.mkdir()
    shutil.copy2(SOLVER, work / "arc_solver.py")
    shutil.copy2(SCHEDULER, work / "arc_sched.py")
    _enable_task_loo(work)
    patched_once = (work / "arc_solver.py").read_text(encoding="utf-8")
    assert patched_once.count('ARC_TASK_LOO", "0"') == 2
    assert patched_once.count('ARC_TASK_LOO_STAGED') == 2
    assert 'ARC_TASK_LOO_SCOPE' in patched_once
    assert 'ARC_TASK_LOO_HEAD_SCALE' in patched_once
    assert 'pre_loo_head' in patched_once
    assert '"embed_tokens" not in name' in patched_once
    assert '"q_proj", "k_proj", "v_proj", "o_proj"' in patched_once
    scheduler = (work / "arc_sched.py").read_text(encoding="utf-8")
    assert 'ARC_TASK_LOO_NO_TAIL' in scheduler
