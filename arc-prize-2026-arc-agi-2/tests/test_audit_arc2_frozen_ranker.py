from __future__ import annotations

import numpy as np

from src.audit_arc2_frozen_ranker import normalized_distance


def test_distance_requires_matching_shape() -> None:
    source = np.asarray([[1, 1], [1, 1]])
    assert normalized_distance(source, [np.asarray([[1, 1, 1]])]) == 2.0


def test_distance_uses_best_matching_prediction() -> None:
    source = np.asarray([[1, 1], [1, 1]])
    predictions = [
        np.asarray([[0, 0], [0, 0]]),
        np.asarray([[1, 0], [1, 1]]),
    ]
    assert normalized_distance(source, predictions) == 0.25
