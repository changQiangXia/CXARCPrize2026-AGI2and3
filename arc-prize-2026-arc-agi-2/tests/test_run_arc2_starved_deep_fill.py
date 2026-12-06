import importlib.util
from pathlib import Path

import numpy as np


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "run_arc2_starved_deep_fill.py"
)
SPEC = importlib.util.spec_from_file_location("starved_deep", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_fill_only_preserves_two_distinct_attempts():
    second, changed = MODULE.fill_only_attempt_2(
        [[1, 2]],
        [[3, 4]],
        [np.asarray([[5, 6]])],
    )
    assert not changed
    assert np.array_equal(second, [[3, 4]])


def test_fill_only_uses_first_shape_compatible_distinct_candidate():
    second, changed = MODULE.fill_only_attempt_2(
        [[7, 8]],
        [[7, 8]],
        [
            np.asarray([[1]]),
            np.asarray([[7, 8]]),
            np.asarray([[9, 0]]),
        ],
    )
    assert changed
    assert np.array_equal(second, [[9, 0]])


def test_fill_only_keeps_duplicate_when_no_candidate_exists():
    second, changed = MODULE.fill_only_attempt_2(
        [[7, 8]],
        [[7, 8]],
        [],
    )
    assert not changed
    assert np.array_equal(second, [[7, 8]])
