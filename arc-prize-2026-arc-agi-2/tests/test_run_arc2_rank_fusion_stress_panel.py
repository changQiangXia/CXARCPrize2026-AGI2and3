from src.run_arc2_rank_fusion_stress_panel import select_gain_tasks


def evaluation(*, lost=(), **deltas):
    return {
        "fused": {"lost": list(lost)},
        "task_deltas": deltas,
    }


def test_select_gain_tasks_requires_two_positive_tasks():
    selected, status = select_gain_tasks(
        evaluation(a=0.5, b=0.0, c=1.0)
    )

    assert selected == ["a", "c"]
    assert status == "ready_for_seed_y"


def test_select_gain_tasks_stops_on_single_gain():
    selected, status = select_gain_tasks(
        evaluation(a=0.5, b=0.0)
    )

    assert selected == []
    assert status == "inconclusive_fewer_than_two_seed_x_gain_tasks"


def test_select_gain_tasks_kills_on_any_loss():
    selected, status = select_gain_tasks(
        evaluation(lost=["c"], a=0.5, b=0.5, c=-1.0)
    )

    assert selected == []
    assert status == "kill_seed_x_rank_fusion_loss"
