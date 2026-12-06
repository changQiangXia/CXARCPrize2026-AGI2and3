"""Tests for the disjoint heldout replication panel builder."""

from __future__ import annotations

import json
from pathlib import Path

from src.build_arc2_holdout_replication_panel import _largest_remainder


def test_largest_remainder_preserves_total() -> None:
    quota = _largest_remainder({0: 3, 1: 5, 2: 2}, 10)
    assert sum(quota.values()) == 10
    assert all(value >= 0 for value in quota.values())


def test_existing_replication_manifest_is_disjoint() -> None:
    path = Path(
        "research/arc2_nabidnur_replication32/panel_manifest.json"
    )
    if not path.exists():
        return
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert manifest["task_count"] == 32
    assert manifest["selection_uses_answers"] is False
    assert not set(manifest["tasks"]) & set(
        json.loads(
            Path(
                "research/arc2_nabidnur_sft_confirmation24/solutions.json"
            ).read_text(encoding="utf-8")
        )
    )
