from __future__ import annotations

import numpy as np

from src.arc2_halfcost_frozen_overlay import overlay_frozen_primary


def test_freezes_primary_top1_and_uses_novel_pooled_second() -> None:
    primary = {
        "a": [np.asarray([[1]]), np.asarray([[2]])],
        "b": [np.asarray([[3]]), np.asarray([[4]])],
    }
    pooled = {
        "a": [np.asarray([[9]]), np.asarray([[1]])],
        "b": [np.asarray([[3]]), np.asarray([[3]])],
    }
    selected, diagnostics = overlay_frozen_primary(primary, pooled)
    assert np.array_equal(selected["a"][0], [[1]])
    assert np.array_equal(selected["a"][1], [[9]])
    assert np.array_equal(selected["b"][0], [[3]])
    assert np.array_equal(selected["b"][1], [[4]])
    assert diagnostics["a"]["source"] == "pooled_novel"
    assert diagnostics["b"]["source"] == "primary_secondary"
    assert diagnostics["a"]["frozen_primary"] is True


def test_empty_output_stays_empty() -> None:
    selected, diagnostics = overlay_frozen_primary({}, {})
    assert selected == {}
    assert diagnostics == {}
