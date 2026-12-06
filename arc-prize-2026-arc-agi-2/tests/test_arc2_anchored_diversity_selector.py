from __future__ import annotations

from src.arc2_anchored_diversity_selector import (
    overlay_anchored_novelty,
    select_output,
)


def _sample(grid, score):
    return {
        "solution": grid,
        "score_aug": [score],
        "beam_score": score,
    }


def test_rejects_novel_adapter_without_primary_top1_anchor() -> None:
    samples = {
        "v1.out0": _sample([[1]], 1.0),
        "v2.out0": _sample([[1]], 1.0),
        "v3.out0": _sample([[1]], 1.0),
        "v4.out0": _sample([[2]], 2.0),
        "v5.p3.out0": _sample([[3]], 0.1),
        "v6.p3.out0": _sample([[4]], 0.2),
    }
    selection = select_output(samples)
    assert [grid.tolist() for grid in selection.attempts] == [[[1]], [[2]]]
    assert selection.diagnostics["alternate_rejected_unanchored"] is True


def test_allows_second_adapter_grid_after_primary_top1_anchor() -> None:
    samples = {
        "v1.out0": _sample([[1]], 1.0),
        "v2.out0": _sample([[1]], 1.0),
        "v3.out0": _sample([[1]], 1.0),
        "v4.out0": _sample([[2]], 2.0),
        "v5.p3.out0": _sample([[1]], 0.1),
        "v6.p3.out0": _sample([[3]], 0.2),
    }
    selection = select_output(samples)
    assert [grid.tolist() for grid in selection.attempts] == [[[1]], [[3]]]
    assert selection.diagnostics["alternate_filled"] is True
    assert selection.diagnostics["adapter_anchor_in_primary"] is True


def test_pins_primary_top1_while_using_fused_pool_for_attempt2() -> None:
    samples = {
        "v1.out0": _sample([[1]], 0.1),
        "v2.out0": _sample([[1]], 0.1),
        "v3.out0": _sample([[2]], 1.0),
        "v4.out0": _sample([[2]], 1.0),
        "v5.p2.out0": _sample([[3]], 0.1),
        "v6.p2.out0": _sample([[3]], 0.1),
        "v7.p2.out0": _sample([[3]], 0.1),
        "v8.p3.out0": _sample([[4]], 0.1),
    }
    selection = select_output(samples)
    assert [grid.tolist() for grid in selection.attempts] == [[[1]], [[3]]]
    assert selection.diagnostics["adapter_anchor_in_primary"] is False
    assert selection.diagnostics["alternate_filled"] is False


def test_overlay_preserves_untriggered_baseline_bytes() -> None:
    baseline = {
        "aaaaaaaa": [
            {"attempt_1": [[1]], "attempt_2": [[2]]}
        ]
    }
    samples = {
        "aaaaaaaa_0": {
            "v1.out0": _sample([[1]], 1.0),
            "v2.out0": _sample([[1]], 1.0),
            "v3.out0": _sample([[1]], 1.0),
            "v4.out0": _sample([[2]], 2.0),
            "v5.p3.out0": _sample([[3]], 0.1),
        }
    }
    treated, diagnostics = overlay_anchored_novelty(samples, baseline)
    assert treated == baseline
    assert diagnostics["aaaaaaaa_0"]["adapter_anchor_in_primary"] is False


def test_overlay_changes_only_attempt2_after_double_anchor() -> None:
    baseline = {
        "aaaaaaaa": [
            {"attempt_1": [[1]], "attempt_2": [[2]]}
        ]
    }
    samples = {
        "aaaaaaaa_0": {
            "v1.out0": _sample([[1]], 1.0),
            "v2.out0": _sample([[1]], 1.0),
            "v3.out0": _sample([[1]], 1.0),
            "v4.out0": _sample([[2]], 2.0),
            "v5.p3.out0": _sample([[1]], 0.1),
            "v6.p3.out0": _sample([[3]], 0.2),
            "v7.p3.out0": _sample([[3]], 0.25),
            "v8.p3.out0": _sample([[1]], 0.1),
        }
    }
    treated, diagnostics = overlay_anchored_novelty(samples, baseline)
    assert treated["aaaaaaaa"][0]["attempt_1"] == baseline["aaaaaaaa"][0]["attempt_1"]
    assert treated["aaaaaaaa"][0]["attempt_2"] == [[3]]
    assert diagnostics["aaaaaaaa_0"]["selected"] is True


def test_overlay_support_threshold_is_explicit() -> None:
    baseline = {
        "aaaaaaaa": [
            {"attempt_1": [[1]], "attempt_2": [[2]]}
        ]
    }
    samples = {
        "aaaaaaaa_0": {
            "v1.out0": _sample([[1]], 1.0),
            "v2.out0": _sample([[1]], 1.0),
            "v3.out0": _sample([[2]], 2.0),
            "v4.out0": _sample([[2]], 2.0),
            "v5.p3.out0": _sample([[1]], 0.1),
            "v6.p3.out0": _sample([[3]], 0.2),
            "v7.p3.out0": _sample([[3]], 0.25),
            "v8.p3.out0": _sample([[1]], 0.1),
        }
    }
    strict, strict_diag = overlay_anchored_novelty(
        samples,
        baseline,
        min_support_ratio=0.75,
    )
    relaxed, relaxed_diag = overlay_anchored_novelty(
        samples,
        baseline,
        min_support_ratio=0.4,
    )
    assert strict == baseline
    assert strict_diag["aaaaaaaa_0"]["selected"] is False
    assert relaxed["aaaaaaaa"][0]["attempt_2"] == [[3]]
    assert relaxed_diag["aaaaaaaa_0"]["selected"] is True


def test_overlay_can_require_novelty_within_adapter_rank_two() -> None:
    baseline = {
        "aaaaaaaa": [
            {"attempt_1": [[1]], "attempt_2": [[2]]}
        ]
    }
    samples = {
        "aaaaaaaa_0": {
            "v1.out0": _sample([[1]], 1.0),
            "v2.out0": _sample([[2]], 2.0),
            "v3.out0": _sample([[1]], 0.1),
            "v4.out0": _sample([[2]], 0.2),
            "v5.p3.out0": _sample([[1]], 0.01),
            "v6.p3.out0": _sample([[3]], 0.02),
            "v7.p3.out0": _sample([[4]], 0.03),
            "v8.p3.out0": _sample([[3]], 0.04),
            "v9.p3.out0": _sample([[1]], 0.01),
        }
    }
    unrestricted, _ = overlay_anchored_novelty(
        samples,
        baseline,
        min_support_ratio=0.5,
        max_novel_rank=None,
    )
    rank_two, diagnostics = overlay_anchored_novelty(
        samples,
        baseline,
        min_support_ratio=0.5,
        max_novel_rank=2,
    )
    assert unrestricted["aaaaaaaa"][0]["attempt_2"] == [[3]]
    assert rank_two["aaaaaaaa"][0]["attempt_2"] == [[3]]
    assert diagnostics["aaaaaaaa_0"]["novel_adapter_rank"] == 2


def test_overlay_rank_two_cap_rejects_rank_three_novelty() -> None:
    baseline = {
        "aaaaaaaa": [
            {"attempt_1": [[1]], "attempt_2": [[2]]}
        ]
    }
    samples = {
        "aaaaaaaa_0": {
            "v1.out0": _sample([[1]], 1.0),
            "v2.out0": _sample([[2]], 2.0),
            "v3.out0": _sample([[1]], 0.1),
            "v4.out0": _sample([[2]], 0.2),
            "v5.p3.out0": _sample([[1]], 0.01),
            "v6.p3.out0": _sample([[2]], 0.02),
            "v7.p3.out0": _sample([[3]], 0.03),
            "v8.p3.out0": _sample([[3]], 0.04),
            "v9.p3.out0": _sample([[1]], 0.01),
            "v10.p3.out0": _sample([[2]], 0.02),
        }
    }
    treated, diagnostics = overlay_anchored_novelty(
        samples,
        baseline,
        min_support_ratio=0.5,
        max_novel_rank=2,
    )
    assert treated == baseline
    assert diagnostics["aaaaaaaa_0"]["selected"] is False


def test_overlay_rejects_single_vote_novelty() -> None:
    baseline = {
        "aaaaaaaa": [
            {"attempt_1": [[1]], "attempt_2": [[2]]}
        ]
    }
    samples = {
        "aaaaaaaa_0": {
            "v1.out0": _sample([[1]], 0.01),
            "v2.out0": _sample([[2]], 0.02),
            "v3.out0": _sample([[1]], 0.03),
            "v4.p3.out0": _sample([[1]], 0.04),
            "v5.p3.out0": _sample([[3]], 0.05),
        }
    }
    treated, diagnostics = overlay_anchored_novelty(
        samples,
        baseline,
        min_support_ratio=0.5,
        min_novel_support=2,
    )
    assert treated == baseline
    assert diagnostics["aaaaaaaa_0"]["selected"] is False


def test_overlay_can_freeze_full_support_outputs() -> None:
    baseline = {
        "aaaaaaaa": [
            {"attempt_1": [[1]], "attempt_2": [[2]]}
        ]
    }
    samples = {
        "aaaaaaaa_0": {
            "v1.out0": _sample([[1]], 0.01),
            "v2.out0": _sample([[1]], 0.01),
            "v3.out0": _sample([[1]], 0.01),
            "v5.p3.out0": _sample([[1]], 0.01),
            "v6.p3.out0": _sample([[3]], 0.02),
        }
    }
    treated, diagnostics = overlay_anchored_novelty(
        samples,
        baseline,
        skip_full_support=True,
    )
    assert treated == baseline
    assert diagnostics["aaaaaaaa_0"]["selected"] is False
    assert diagnostics["aaaaaaaa_0"]["full_support_frozen"] is True
