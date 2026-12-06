from __future__ import annotations

from src.arc2_legal_grid_dfs import (
    DIGIT_IDS,
    EOS_ID,
    NEWLINE_ID,
    GridState,
    advance_grid_state,
    can_end_grid,
    inference_turbo_dfs_legal,
    legal_next_tokens,
)


def test_rectangular_state_sequence() -> None:
    state = GridState()
    for token in (1, 2, NEWLINE_ID, 3, 4):
        state = advance_grid_state(state, token)
        assert state is not None
    assert state == GridState(completed_rows=1, current_width=2, fixed_width=2)
    assert can_end_grid(state)
    assert EOS_ID in legal_next_tokens(state)


def test_ragged_and_midrow_end_are_illegal() -> None:
    state = GridState()
    for token in (1, 2, NEWLINE_ID, 3):
        state = advance_grid_state(state, token)
        assert state is not None
    assert advance_grid_state(state, NEWLINE_ID) is None
    assert not can_end_grid(state)
    assert EOS_ID not in legal_next_tokens(state)
    assert set(legal_next_tokens(state)).issubset(set(DIGIT_IDS))


def test_empty_grid_cannot_end() -> None:
    assert not can_end_grid(GridState())
    assert EOS_ID not in legal_next_tokens(GridState())


class _FakeModel:
    def __init__(self):
        import torch

        self.device = torch.device("cpu")
        self.sequence = [1, 2, NEWLINE_ID, 3, 4, EOS_ID]
        self.calls = 0

    def __call__(self, **kwargs):
        import torch

        token = self.sequence[self.calls]
        self.calls += 1
        logits = torch.full((1, 1, 16), -20.0)
        logits[0, 0, token] = 10.0
        return type(
            "Output",
            (),
            {"logits": logits, "past_key_values": None},
        )()


def test_legal_dfs_recovers_one_rectangular_grid() -> None:
    model = _FakeModel()
    result = inference_turbo_dfs_legal(
        model,
        [[11, 12]],
        max_new_tokens=16,
        max_score=1.61,
        end_time=10**12,
        window=5.0,
    )
    assert [beams[0][1] for _, beams in result] == [
        [1, 2, NEWLINE_ID, 3, 4, EOS_ID]
    ]
