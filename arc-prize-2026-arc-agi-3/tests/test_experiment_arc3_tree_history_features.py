import numpy as np

from src.arc3_counterfactual_effect import FEATURE_NAMES
from src.experiment_arc3_tree_history_features import (
    HISTORY_FEATURE_NAMES,
    HISTORY_FEATURE_SETS,
    _extended_features,
    _trailing_run,
)


def test_trailing_run_counts_only_final_same_action():
    assert _trailing_run([]) == 0
    assert _trailing_run([1, 2, 2, 2]) == 3
    assert _trailing_run([2, 2, 1]) == 1


def test_extended_features_append_one_value_per_history_feature():
    board = np.asarray([[0, 1], [1, 0]], dtype=np.int16)
    values = _extended_features(board, 2, [1, 2, 2, 2])

    assert len(values) == len(FEATURE_NAMES) + len(HISTORY_FEATURE_NAMES)
    assert len(HISTORY_FEATURE_NAMES) == 8
    assert values[len(FEATURE_NAMES) + 1] > 0


def test_short_window_candidate_fraction_uses_last_three_actions():
    board = np.zeros((3, 3), dtype=np.int16)
    values = _extended_features(board, 4, [1, 4, 4, 4])
    offset = len(FEATURE_NAMES)

    assert values[offset + 5] == 1.0


def test_run_only_feature_set_uses_three_history_values():
    board = np.zeros((3, 3), dtype=np.int16)
    values = _extended_features(
        board,
        2,
        [2, 2, 2],
        HISTORY_FEATURE_SETS["run_only"],
    )

    assert len(values) == len(FEATURE_NAMES) + 3
