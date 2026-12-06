import numpy as np

from src.arc2_structural_diversity_selector import (
    _consensus3_choice,
    select_output,
    split_passes,
)


def _sample(grid, beam, aug):
    return {
        "solution": np.asarray(grid, dtype=int),
        "beam_score": beam,
        "score_aug": list(aug),
    }


def test_agreement_uses_more_structurally_distinct_runner_up() -> None:
    samples = {
        "task_0.a.out0": _sample(
            [[1, 1], [1, 1]],
            beam=0.0,
            aug=[0.0] * 8,
        ),
        "task_0.b.out0": _sample(
            [[1, 1], [1, 1]],
            beam=0.0,
            aug=[0.0] * 8,
        ),
        "task_0.a.out1": _sample(
            [[1, 1], [1, 2]],
            beam=2.5,
            aug=[0.0] * 8,
        ),
        "task_0.a.out2": _sample(
            [[2, 2], [2, 2]],
            beam=-0.1,
            aug=[0.2] * 8,
        ),
    }
    selection = select_output(samples)
    assert np.array_equal(selection.attempts[0], [[1, 1], [1, 1]])
    assert np.array_equal(selection.attempts[1], [[2, 2], [2, 2]])
    assert selection.diagnostics["selector_agreement"] is True
    assert selection.diagnostics["structural_tie"] == "probmul"


def test_disagreement_keeps_probmul_hedge() -> None:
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
    }
    selection = select_output(samples)
    assert np.array_equal(selection.attempts[0], [[1, 1], [1, 1]])
    assert np.array_equal(selection.attempts[1], [[2, 2], [2, 2]])
    assert selection.diagnostics["source"] == "probmul_disagreement"


def test_adapter_diversity_requires_high_support_and_novel_grid() -> None:
    samples = {
        "task_0.a.out0": _sample(
            [[1, 1], [1, 1]],
            beam=0.0,
            aug=[0.0] * 8,
        ),
        "task_0.a.out1": _sample(
            [[1, 1], [1, 1]],
            beam=0.0,
            aug=[0.0] * 8,
        ),
        "task_0.a.out2": _sample(
            [[2, 2], [2, 2]],
            beam=1.0,
            aug=[1.0] * 8,
        ),
        "task_0.p3.out0": _sample(
            [[3, 3], [3, 3]],
            beam=10.0,
            aug=[2.0] * 8,
        ),
        "task_0.p3.out1": _sample(
            [[3, 3], [3, 3]],
            beam=10.0,
            aug=[2.0] * 8,
        ),
    }
    selection = select_output(samples)
    assert np.array_equal(selection.attempts[0], [[1, 1], [1, 1]])
    assert np.array_equal(selection.attempts[1], [[3, 3], [3, 3]])
    assert selection.diagnostics["source"] == "adapter_diversity"
    assert selection.diagnostics["alternate_filled"] is True


def test_lux_b_pass_is_treated_as_secondary() -> None:
    samples = {
        "task_0.a.out0": _sample(
            [[1, 1], [1, 1]],
            beam=0.0,
            aug=[0.0] * 8,
        ),
        "task_0.a.b.out0": _sample(
            [[2, 2], [2, 2]],
            beam=0.0,
            aug=[1.0] * 8,
        ),
    }
    primary, secondary, adapter = split_passes(samples)
    assert len(primary) == 1
    assert len(secondary) == 1
    assert len(adapter) == 0

    evgen_primary, evgen_secondary, _ = split_passes(
        {
            "task_0.a.out0": samples["task_0.a.out0"],
            "task_0.a.second.out0": samples["task_0.a.b.out0"],
        }
    )
    assert len(evgen_primary) == 1
    assert len(evgen_secondary) == 1


def test_consensus3_requires_support_in_both_passes() -> None:
    primary = {
        "task_0.a.out0": _sample(
            [[3, 3], [3, 3]],
            beam=0.0,
            aug=[0.0] * 8,
        ),
        "task_0.a.out1": _sample(
            [[1, 1], [1, 1]],
            beam=10.0,
            aug=[10.0] * 8,
        ),
    }
    secondary = {
        "task_0.a.b.out0": _sample(
            [[3, 3], [3, 3]],
            beam=0.0,
            aug=[0.0] * 8,
        ),
        "task_0.a.b.out1": _sample(
            [[1, 1], [1, 1]],
            beam=10.0,
            aug=[10.0] * 8,
        ),
    }
    choice, diagnostics = _consensus3_choice(
        primary,
        secondary,
        np.asarray([[1, 1], [1, 1]]),
        np.asarray([[2, 2], [2, 2]]),
    )
    assert np.array_equal(choice, [[3, 3], [3, 3]])
    assert diagnostics["appearance"] == 4
    assert diagnostics["best_rank"] == 1

    missing_secondary, diagnostics = _consensus3_choice(
        primary,
        {},
        np.asarray([[1, 1], [1, 1]]),
        np.asarray([[2, 2], [2, 2]]),
    )
    assert missing_secondary is None
    assert diagnostics["appearance"] == 0
