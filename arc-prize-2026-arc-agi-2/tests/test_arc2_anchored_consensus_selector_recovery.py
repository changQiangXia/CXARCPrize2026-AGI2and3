from src.arc2_anchored_consensus_selector import select_output
from tests.test_arc2_anchored_consensus_selector import (
    _base_samples,
    _sample,
)


def test_adapter_can_promote_a_lower_ranked_base_candidate() -> None:
    samples = {
        **_base_samples(),
        "task_0.adapter.p3.out0": _sample(
            [[1, 1], [1, 1]], beam=0.0, aug=[0.0] * 8
        ),
        # This is a lower-ranked base candidate promoted by the adapter.
        "task_0.adapter.p3.out1": _sample(
            [[3, 3], [3, 3]], beam=0.0, aug=[1.5] * 8
        ),
        "task_0.adapter.p3.out2": _sample(
            [[4, 4], [4, 4]], beam=0.0, aug=[2.5] * 8
        ),
    }
    # Add the lower-ranked candidate to the primary pool as rank three.
    samples["task_0.primary.e.out0"] = _sample(
        [[3, 3], [3, 3]], beam=0.0, aug=[3.0] * 8
    )
    # Keep the primary support ratio at the required 0.75 threshold.
    for view in ("f", "g", "h"):
        samples[f"task_0.primary.{view}.out0"] = _sample(
            [[1, 1], [1, 1]], beam=0.0, aug=[0.0] * 8
        )
    selection = select_output(samples)
    assert selection.diagnostics["alternate_filled"]
    assert selection.diagnostics["novel_adapter_rank"] == 2
    assert selection.attempts[1].tolist() == [[3, 3], [3, 3]]
