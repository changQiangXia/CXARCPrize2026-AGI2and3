from __future__ import annotations

from src.run_arc2_holdout_sft_panel import (
    _diversity_merge,
    _top1_view_support,
)


class FakeDecoder:
    def __init__(self, samples):
        self.decoded_results = {"task_0": samples}


def _sample(grid, score_aug=1.0, beam_score=1.0):
    return {
        "solution": grid,
        "score_aug": [score_aug],
        "beam_score": beam_score,
    }


def test_top1_view_support_counts_distinct_views() -> None:
    decoder = FakeDecoder(
        {
            "v1.out0": _sample([[1]]),
            "v2.out0": _sample([[1]]),
            "v3.out0": _sample([[1]]),
            "v4.out0": _sample([[2]]),
        }
    )
    assert _top1_view_support(decoder, "task_0") == (3, 4)


def test_diversity_merge_uses_novel_adapter_grid() -> None:
    control_decoder = FakeDecoder(
        {
            "v1.out0": _sample([[0]]),
            "v2.out0": _sample([[0]]),
            "v3.out0": _sample([[0]]),
            "v4.out0": _sample([[2]]),
        }
    )
    treatment_decoder = FakeDecoder(
        {
            "v1.out0": _sample([[0]]),
            "v2.out0": _sample([[0]]),
            "v3.out0": _sample([[0]]),
            "v4.out0": _sample([[1]]),
        }
    )
    control = {
        "task": [
            {
                "attempt_1": [[0]],
                "attempt_2": [[2]],
            }
        ]
    }
    selected, changes = _diversity_merge(
        control,
        control_decoder,
        treatment_decoder,
    )
    assert selected["task"][0]["attempt_2"] == [[1]]
    assert changes["task_0"]["control_top1_support"] == 3
