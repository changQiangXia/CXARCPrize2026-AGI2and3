from __future__ import annotations

import hashlib
import json

import numpy as np

from src.audit_arc2_verified_search_union import _load_bridge


def test_verified_search_program_allowlist_rejects_audited_false_positives() -> None:
    bridge = _load_bridge()
    assert len(bridge.VERIFIED_PROGRAM_ALLOWLIST) == 46
    assert "mirror_du" in bridge.VERIFIED_PROGRAM_ALLOWLIST
    assert "fill_enclosed |> colour_map" in bridge.VERIFIED_PROGRAM_ALLOWLIST
    assert "mirror_du |> most_common_obj" not in (
        bridge.VERIFIED_PROGRAM_ALLOWLIST
    )
    assert "outline |> fill_enclosed |> colour_map" not in (
        bridge.VERIFIED_PROGRAM_ALLOWLIST
    )
    assert "symmetrize_rot180 |> symmetrize_diag" not in (
        bridge.VERIFIED_PROGRAM_ALLOWLIST
    )


def test_verified_search_content_key_excludes_task_identity() -> None:
    bridge = _load_bridge()
    task = {
        "train": [
            {
                "input": [[0, 1], [1, 0]],
                "output": [[1, 0], [0, 1]],
            }
        ],
        "test": [{"input": [[0, 1], [1, 0]]}],
    }
    first = bridge.content_key(task, task["test"][0]["input"])
    renamed = json.loads(json.dumps(task))
    second = bridge.content_key(
        renamed,
        renamed["test"][0]["input"],
    )
    assert first == second
    assert first == hashlib.sha256(
        json.dumps(
            {
                "train": task["train"],
                "test_input": task["test"][0]["input"],
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()


def test_valid_grid_accepts_only_bounded_integer_arc_grids() -> None:
    bridge = _load_bridge()
    assert bridge.valid_grid(np.asarray([[0, 9], [3, 4]], dtype=int))
    assert not bridge.valid_grid([[0, 1], [1, 0]])
    assert not bridge.valid_grid(np.asarray([[0, 10]]))
    assert not bridge.valid_grid(np.zeros((0, 2), dtype=int))
    assert not bridge.valid_grid(np.zeros((2, 31), dtype=int))
