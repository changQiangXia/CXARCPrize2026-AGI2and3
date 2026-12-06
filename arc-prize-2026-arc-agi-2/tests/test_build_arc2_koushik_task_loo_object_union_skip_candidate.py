"""Tests for the Koushik task-LOO shadow candidate."""

from __future__ import annotations

import json

from src.build_arc2_koushik_task_loo_object_union_skip_candidate import (
    KERNEL_ID,
    build,
)


def test_task_loo_candidate_preserves_parent_and_patches_solver(
    tmp_path,
) -> None:
    manifest = build(tmp_path / "candidate")
    notebook = json.loads(
        (
            tmp_path
            / "candidate"
            / "candidate_arc2_koushik_task_loo_object_union_skip.ipynb"
        ).read_text()
    )
    sources = [
        "".join(cell.get("source", []))
        for cell in notebook["cells"]
    ]
    joined = "\n".join(sources)
    assert manifest["kernel_id"] == KERNEL_ID
    assert manifest["construction_checks"]["loo_module_present"]
    assert "from arc2_task_loo_training import (" in joined
    assert "append_task_loo_rows(" in joined
    assert "ARC_SKIP_TASKS_FILE" in joined
    assert 'after["attempt_1"] == before["attempt_1"]' in joined
