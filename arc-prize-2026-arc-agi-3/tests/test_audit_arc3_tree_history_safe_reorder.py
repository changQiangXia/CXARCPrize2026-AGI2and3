from src.audit_arc3_tree_history_safe_reorder import _safe_reorder


def _row(record_id, prediction, top2, positives):
    return {
        "record_id": record_id,
        "game": "g",
        "prediction": prediction,
        "top2": top2,
        "positive_actions": positives,
    }


def test_safe_reorder_changes_order_but_preserves_candidate_set():
    base = [_row("a", "UP", ["UP", "DOWN"], ["DOWN"])]
    alternative = [_row("a", "DOWN", ["DOWN", "UP"], ["DOWN"])]

    treatment, changed = _safe_reorder(base, alternative)

    assert changed == 1
    assert treatment[0]["prediction"] == "DOWN"
    assert treatment[0]["top2"] == ["DOWN", "UP"]
    assert set(treatment[0]["top2"]) == set(base[0]["top2"])


def test_safe_reorder_ignores_alternative_outside_base_top_two():
    base = [_row("a", "UP", ["UP", "DOWN"], ["LEFT"])]
    alternative = [_row("a", "LEFT", ["LEFT", "UP"], ["LEFT"])]

    treatment, changed = _safe_reorder(base, alternative)

    assert changed == 0
    assert treatment[0]["prediction"] == "UP"
    assert treatment[0]["top2"] == ["UP", "DOWN"]
