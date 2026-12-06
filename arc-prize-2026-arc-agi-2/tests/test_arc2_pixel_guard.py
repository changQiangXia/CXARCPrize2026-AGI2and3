from __future__ import annotations

import numpy as np

from src.arc2_pixel_guard import guard_output


def _sample(
    grid: list[list[int]],
    *,
    view: str,
    score: float = 1.0,
) -> dict:
    return {
        "solution": np.asarray(grid),
        "beam_score": 1.0,
        "score_aug": [score, score, score, score],
        "_view": view,
    }


def _pool(
    primary: list[list[list[int]]],
    secondary: list[list[list[int]]],
) -> dict[str, dict]:
    samples = {}
    for index, grid in enumerate(primary):
        view = f"a{index // 2}"
        samples[f"{view}.out{index}"] = _sample(grid, view=view)
    for index, grid in enumerate(secondary):
        view = f"b{index // 2}.second"
        samples[f"{view}.out{index}"] = _sample(grid, view=view)
    return samples


def test_guard_abstains_without_supermajority() -> None:
    attempt1 = np.asarray([[1, 1], [1, 1]])
    attempt2 = np.asarray([[2, 2], [2, 2]])
    pool = _pool(
        [attempt1.tolist(), attempt2.tolist()],
        [attempt1.tolist()],
    )
    guarded, details = guard_output(pool, attempt1, attempt2)
    assert np.array_equal(guarded, attempt2)
    assert details["attempt1_unchanged"] is True


def test_high_quorum_can_repair_pixels() -> None:
    attempt1 = np.zeros((3, 3), dtype=int)
    attempt2 = np.zeros((3, 3), dtype=int)
    repaired = attempt2.copy()
    repaired[1, 1] = 4
    candidates = []
    for value in range(1, 11):
        candidate = repaired.copy()
        candidate[0, 0] = value % 10
        candidates.append(candidate.tolist())
    pool = _pool(candidates[:5], candidates[5:])
    guarded, details = guard_output(pool, attempt1, attempt2)
    assert guarded[1, 1] == 4
    assert details["high_quorum_changed"] is True


def test_agreement_runner_up_is_retained_when_guard_is_noop() -> None:
    attempt1 = np.asarray([[1, 1], [1, 1]])
    attempt2 = np.asarray([[2, 2], [2, 2]])
    runner_up = np.asarray([[3, 3], [3, 3]])
    pool = _pool(
        [attempt1.tolist(), runner_up.tolist()],
        [attempt1.tolist()],
    )
    guarded, details = guard_output(pool, attempt1, attempt2)
    assert np.array_equal(guarded, runner_up)
    assert details["fallback_runner_up"] is True
    assert details["source"] == "pass_a_runner_up"


def test_three_vote_repair_is_diagnostic_when_top1_disagrees() -> None:
    attempt1 = np.zeros((3, 3), dtype=int)
    attempt2 = np.ones((3, 3), dtype=int)
    alternative1 = attempt2.copy()
    alternative1[1, 1] = 4
    alternative2 = alternative1.copy()
    alternative2[0, 0] = 3
    other = np.full((3, 3), 7, dtype=int)
    pool = _pool(
        [
            alternative1.tolist(),
            alternative1.tolist(),
            alternative2.tolist(),
        ],
        [
            other.tolist(),
            other.tolist(),
            alternative2.tolist(),
        ],
    )
    guarded, details = guard_output(pool, attempt1, attempt2)
    assert np.array_equal(guarded, attempt2)
    assert details["guarded_changed"] is True
    assert details["high_quorum_changed"] is False
    assert details["guarded_used"] is False


def test_secondary_dual_metric_runner_up_hedges_top1_disagreement() -> None:
    attempt1 = np.zeros((3, 3), dtype=int)
    attempt2 = np.ones((3, 3), dtype=int)
    primary_runner_up = np.full((3, 3), 2, dtype=int)
    secondary_top = np.full((3, 3), 7, dtype=int)
    secondary_runner_up = np.full((3, 3), 4, dtype=int)
    samples = {
        "a0.out0": _sample(attempt1.tolist(), view="a0"),
        "a1.out0": _sample(attempt1.tolist(), view="a1"),
        "a2.out0": _sample(primary_runner_up.tolist(), view="a2"),
        "b0.second.out0": _sample(secondary_top.tolist(), view="b0"),
        "b1.second.out0": _sample(secondary_top.tolist(), view="b1"),
        "b2.second.out0": _sample(secondary_top.tolist(), view="b2"),
        "b3.second.out0": _sample(secondary_top.tolist(), view="b3"),
        "b4.second.out0": _sample(
            secondary_runner_up.tolist(),
            view="b4",
            score=0.0,
        ),
        "b5.second.out0": _sample(
            secondary_runner_up.tolist(),
            view="b5",
            score=0.0,
        ),
        "b6.second.out0": _sample(
            secondary_runner_up.tolist(),
            view="b6",
            score=0.0,
        ),
    }
    guarded, details = guard_output(samples, attempt1, attempt2)
    assert np.array_equal(guarded, secondary_runner_up)
    assert details["source"] == "secondary_dual_metric_runner_up"
    assert details["secondary_dual_metric"] is True
    assert details["secondary_support"] == 3


def test_secondary_dual_metric_runner_up_requires_three_views() -> None:
    attempt1 = np.zeros((3, 3), dtype=int)
    attempt2 = np.ones((3, 3), dtype=int)
    primary_runner_up = np.full((3, 3), 2, dtype=int)
    secondary_top = np.full((3, 3), 7, dtype=int)
    secondary_runner_up = np.full((3, 3), 4, dtype=int)
    samples = {
        "a0.out0": _sample(attempt1.tolist(), view="a0"),
        "a1.out0": _sample(attempt1.tolist(), view="a1"),
        "a2.out0": _sample(primary_runner_up.tolist(), view="a2"),
        "b0.second.out0": _sample(secondary_top.tolist(), view="b0"),
        "b1.second.out0": _sample(secondary_top.tolist(), view="b1"),
        "b2.second.out0": _sample(secondary_top.tolist(), view="b2"),
        "b3.second.out0": _sample(secondary_top.tolist(), view="b3"),
        "b4.second.out0": _sample(
            secondary_runner_up.tolist(),
            view="b4",
            score=0.0,
        ),
        "b5.second.out0": _sample(
            secondary_runner_up.tolist(),
            view="b5",
            score=0.0,
        ),
    }
    guarded, details = guard_output(samples, attempt1, attempt2)
    assert np.array_equal(guarded, attempt2)
    assert details["secondary_dual_metric"] is True
    assert details["secondary_support"] == 2


def test_all_secondary_tags_are_independent_passes() -> None:
    attempt1 = np.asarray([[1]])
    attempt2 = np.asarray([[2]])
    for tag in (".p2", ".b", ".second"):
        samples = {
            "a.out0": _sample([[1], [1]], view="a"),
            f"b{tag}.out0": _sample(
                [[1], [1]],
                view=f"b{tag}",
            ),
        }
        guarded, details = guard_output(samples, attempt1, attempt2)
        assert np.array_equal(guarded, attempt2)
        assert details["secondary_candidates"] >= 1
