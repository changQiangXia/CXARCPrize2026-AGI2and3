from src.audit_arc3_tree_untried_gate import _paired_gate_outcomes


def _row(*, top1, top2, intersection, positives):
    return {
        "tree_top1": top1,
        "tree_top2": top2,
        "intersection": intersection,
        "positive_actions": positives,
    }


def test_paired_gate_counts_rejected_and_missed_candidates_on_one_denominator():
    rows = [
        _row(
            top1="UP",
            top2=["UP", "LEFT"],
            intersection=["UP", "LEFT"],
            positives=["UP"],
        ),
        _row(
            top1="SPACE",
            top2=["SPACE", "UP"],
            intersection=["UP"],
            positives=["SPACE"],
        ),
        _row(
            top1="LEFT",
            top2=["LEFT", "SPACE"],
            intersection=[],
            positives=["SPACE"],
        ),
    ]

    outcomes = _paired_gate_outcomes(rows)

    assert outcomes["denominator"] == 3
    assert outcomes["full"] == {"top1_hits": 2, "top2_hits": 3}
    assert outcomes["filter_to_intersection"] == {
        "accepted": 2,
        "top1_hits": 1,
        "top2_hits": 1,
    }
    assert outcomes["filtered_minus_full"] == {
        "top1_hits": -1,
        "top2_hits": -2,
    }
