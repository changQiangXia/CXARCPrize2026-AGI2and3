"""Tests for the deterministic mixed-colour D4 subset builder."""

from __future__ import annotations

import json
from pathlib import Path

from src.build_arc2_holdout_mixed_colour_subset import _stable_slot


def test_stable_slot_is_deterministic_and_in_range() -> None:
    first = _stable_slot("task-a", 3)
    second = _stable_slot("task-a", 3)
    assert first == second
    assert 0 <= first < 16
    assert _stable_slot("task-a", 4) != _stable_slot("task-b", 4)


def test_existing_manifest_shape_if_built() -> None:
    manifest_path = Path(
        "/root/arc2_artifacts/datasets/"
        "arc2_nabidnur_holdout760_d4_mix8/manifest.json"
    )
    if not manifest_path.exists():
        return
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["tasks"] == 760
    assert manifest["rows"] == 6080
    assert manifest["evaluation_task_overlap"] == []
    assert manifest["provided_test_task_overlap"] == []
    assert manifest["heldout_task_overlap"] == []
