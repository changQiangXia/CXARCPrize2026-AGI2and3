from __future__ import annotations

import json
from pathlib import Path

from src.select_arc2_holdout_confirmation_panel import _largest_remainder


ROOT = Path(__file__).resolve().parents[1]
HOLDOUT = ROOT / "research" / "arc2_nabidnur_sft_holdout240_d4"
PANEL = ROOT / "research" / "arc2_nabidnur_sft_confirmation24"
EVAL_PANEL = ROOT / "research" / "arc2_nabidnur_sft_confirmation16_eval"


def test_largest_remainder_preserves_total() -> None:
    assert _largest_remainder({0: 51, 1: 59, 2: 56, 3: 57}, 22) == {
        0: 5,
        1: 6,
        2: 5,
        3: 6,
    }


def test_holdout_corpus_is_task_disjoint() -> None:
    manifest = json.loads(
        (HOLDOUT / "dataset_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["train_tasks"] == 760
    assert manifest["heldout_tasks"] == 240
    assert manifest["rows"] == 6080
    assert manifest["views"] == [0, 16, 32, 48, 64, 80, 96, 112]
    assert manifest["evaluation_task_overlap"] == 0
    assert manifest["heldout_training_task_overlap"] == 0


def test_fixed_confirmation_panel_manifest() -> None:
    manifest = json.loads(
        (PANEL / "panel_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["task_count"] == 24
    assert manifest["test_output_count"] == 27
    assert len(set(manifest["tasks"])) == 24
    assert manifest["registered_before_adapter_training"] is True
    assert manifest["selection_uses_answers"] is False


def test_eval_confirmation_panel_is_task_disjoint() -> None:
    manifest = json.loads(
        (EVAL_PANEL / "panel_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["task_count"] == 16
    assert manifest["test_output_count"] == 18
    assert len(set(manifest["tasks"])) == 16
    assert not set(manifest["tasks"]) & set(manifest["excluded_pilot_tasks"])
    assert manifest["selection_uses_answers"] is False
