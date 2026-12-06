import importlib.util
from pathlib import Path


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "audit_arc2_demo_swap_full_panel.py"
)
SPEC = importlib.util.spec_from_file_location("demo_swap_audit", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def candidate(grid, dc_ttt, dc_base):
    return {
        "grid": grid,
        "dc_ttt": [[dc_ttt]],
        "dc_base": [[dc_base]],
    }


def test_fixed_dc_policy_preserves_attempt1_and_excludes_duplicate_grid():
    entry = {
        "dc_scored": True,
        "candidates": [
            candidate([[1]], 0.1, 0.4),
            candidate([[1]], 0.0, 0.0),
            candidate([[2]], 0.2, 0.3),
            candidate([[3]], 0.05, 0.1),
        ],
    }

    order = MODULE.POLICIES["fixed_S0_attempt1_DC_ttt_attempt2"](entry)

    assert order == [0, 3]


def test_borda_order_uses_s0_rank_plus_dc_rank():
    entry = {
        "dc_scored": True,
        "candidates": [
            candidate([[0]], 1.0, 1.0),
            candidate([[1]], 3.0, 3.0),
            candidate([[2]], 0.0, 0.0),
            candidate([[3]], 2.0, 2.0),
        ],
    }

    # S0 ranks are [0, 1, 2, 3], DC ranks are [2, 3, 0, 1].
    # Borda sums are [2, 4, 2, 4], with S0 order breaking ties.
    assert MODULE.borda_order(entry, "ttt") == [0, 2, 1, 3]


def test_policy_metrics_track_attempt2_only_gain():
    outputs = {
        "aaaaaaaa_0": {
            "dc_scored": True,
            "candidates": [
                candidate([[0]], 0.0, 0.0),
                candidate([[1]], 1.0, 1.0),
                candidate([[2]], -1.0, -1.0),
            ],
        }
    }
    solutions = {"aaaaaaaa": [[[2]]]}

    result = MODULE.evaluate_policy(
        outputs,
        solutions,
        MODULE.POLICIES["fixed_S0_attempt1_DC_ttt_attempt2"],
        {"aaaaaaaa"},
        bootstrap_samples=100,
        seed=0,
    )

    assert result["score"] == 1.0
    assert result["control_score"] == 0.0
    assert result["delta_points"] == 1.0
    assert result["wins"] == ["aaaaaaaa_0"]
    assert result["losses"] == []
    assert result["changed_attempt1"] == 0
    assert result["changed_attempt2"] == 1
    assert result["replacement_precision"] == 1.0
