from src.eval_arc3_counterfactual_direction_effect_trees import _metrics


def _row(game, prediction, top2, positives):
    return {
        "game": game,
        "prediction": prediction,
        "top2": top2,
        "positive_actions": positives,
        "valid_actions": ["UP", "DOWN", "LEFT", "RIGHT"],
    }


def test_metrics_report_state_weighted_and_game_balanced_top2_recall():
    metrics = _metrics(
        [
            _row("a", "UP", ["UP", "DOWN"], ["UP"]),
            _row("a", "UP", ["UP", "DOWN"], ["LEFT"]),
            _row("b", "RIGHT", ["RIGHT", "LEFT"], ["RIGHT"]),
        ]
    )

    assert metrics["top1"] == 2 / 3
    assert metrics["top2_recall"] == 2 / 3
    assert metrics["mean_game_top1"] == 0.75
    assert metrics["mean_game_top2_recall"] == 0.75
    assert metrics["per_game"]["a"]["top2_recall"] == 0.5
    assert metrics["per_game"]["b"]["top2_recall"] == 1.0
