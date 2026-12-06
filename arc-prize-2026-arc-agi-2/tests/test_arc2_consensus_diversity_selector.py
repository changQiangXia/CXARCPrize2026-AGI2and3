import numpy as np

from src.arc2_consensus_diversity_selector import select_output


def _sample(grid, beam, aug):
    return {
        "solution": np.asarray(grid, dtype=int),
        "beam_score": beam,
        "score_aug": list(aug),
    }


def test_attempt_one_is_kgmon_top_one_and_disagreement_uses_probmul_second() -> None:
    samples = {
        "task_0.a.out0": _sample(
            [[1, 1], [1, 1]],
            beam=20.0,
            aug=[0.0] * 8,
        ),
        "task_0.a.out1": _sample(
            [[2, 2], [2, 2]],
            beam=0.0,
            aug=[1.0] * 8,
        ),
        "task_0.a.out2": _sample(
            [[3, 3], [3, 3]],
            beam=0.0,
            aug=[1.0] * 8,
        ),
    }
    selection = select_output(samples)
    assert np.array_equal(selection.attempts[0], [[1, 1], [1, 1]])
    assert selection.diagnostics["source"] == "probmul_disagreement"
    assert len(selection.attempts) == 2


def test_agreement_keeps_kgmon_second_attempt() -> None:
    samples = {
        "task_0.a.out0": _sample(
            [[1, 1], [1, 1]],
            beam=0.0,
            aug=[0.0] * 8,
        ),
        "task_0.a.out1": _sample(
            [[2, 2], [2, 2]],
            beam=1.0,
            aug=[5.0] * 8,
        ),
    }
    selection = select_output(samples)
    assert np.array_equal(selection.attempts[0], [[1, 1], [1, 1]])
    assert selection.diagnostics["source"] == "kgmon_agreement"
