"""Per-branch legal-grid state for ARC token DFS.

The audited turbo-DFS explores all twelve ARC tokens and discards malformed
grids after decoding. Tracking rectangular-grid state per branch lets the same
search spend its wall-clock budget on legal rows instead.
"""

from __future__ import annotations

from dataclasses import dataclass
import time
from collections import defaultdict
from typing import Any


DIGIT_IDS = frozenset(range(10))
NEWLINE_ID = 10
EOS_ID = 15
ARC_TOKEN_IDS = tuple(range(10)) + (NEWLINE_ID, EOS_ID)
MAX_DIM = 30


@dataclass(frozen=True, slots=True)
class GridState:
    completed_rows: int = 0
    current_width: int = 0
    fixed_width: int | None = None

    @property
    def rows(self) -> int:
        return self.completed_rows + int(self.current_width > 0)


def advance_grid_state(state: GridState, token_id: int) -> GridState | None:
    """Return the next state, or ``None`` when the token is illegal."""
    if token_id in DIGIT_IDS:
        if state.completed_rows >= MAX_DIM:
            return None
        if state.current_width >= MAX_DIM:
            return None
        if (
            state.fixed_width is not None
            and state.current_width >= state.fixed_width
        ):
            return None
        return GridState(
            completed_rows=state.completed_rows,
            current_width=state.current_width + 1,
            fixed_width=state.fixed_width,
        )
    if token_id == NEWLINE_ID:
        if state.current_width == 0:
            return None
        if (
            state.fixed_width is not None
            and state.current_width != state.fixed_width
        ):
            return None
        if state.completed_rows + 1 >= MAX_DIM:
            return None
        return GridState(
            completed_rows=state.completed_rows + 1,
            current_width=0,
            fixed_width=(
                state.fixed_width
                if state.fixed_width is not None
                else state.current_width
            ),
        )
    return None


def can_end_grid(state: GridState) -> bool:
    if state.current_width == 0 or state.rows > MAX_DIM:
        return False
    return (
        state.fixed_width is None
        or state.current_width == state.fixed_width
    )


def legal_next_tokens(state: GridState | None) -> tuple[int, ...]:
    if state is None:
        return ()
    legal = []
    if (
        state.completed_rows < MAX_DIM
        and state.current_width < MAX_DIM
        and (
            state.fixed_width is None
            or state.current_width < state.fixed_width
        )
    ):
        legal.extend(range(10))
    if advance_grid_state(state, NEWLINE_ID) is not None:
        legal.append(NEWLINE_ID)
    if can_end_grid(state):
        legal.append(EOS_ID)
    return tuple(legal)


def turbo_dfs_legal(
    model: Any,
    logits: Any,
    max_new_tokens: int,
    max_score: float,
    scores: list[float],
    pos: int,
    cache: Any,
    start_time: float,
    end_time: float,
    window: float,
    states: list[GridState | None],
    *,
    pad_id: int = 13,
) -> dict[int, list[tuple[float, list[int]]]]:
    """Grammar-constrained equivalent of the audited recursive turbo-DFS."""
    import torch

    n = logits.size(0)
    if len(states) != n:
        raise ValueError("one grid state is required per live batch row")
    logits_f = logits.float()
    token_ids = torch.tensor(
        ARC_TOKEN_IDS,
        dtype=torch.long,
        device=logits.device,
    )
    arc_logits = logits_f.index_select(-1, token_ids)
    nll = (
        torch.as_tensor(
            scores,
            dtype=torch.float32,
            device=logits.device,
        ).view(n, 1)
        + torch.logsumexp(logits_f, dim=-1, keepdim=True)
        - arc_logits
    ).cpu()

    suffixes: dict[int, list[tuple[float, list[int]]]] = defaultdict(list)
    candidates: dict[int, list[tuple[float, int, GridState]]] = defaultdict(list)
    for row_id, state in enumerate(states):
        if state is None:
            continue
        for token_index, token_id in enumerate(ARC_TOKEN_IDS):
            score = float(nll[row_id, token_index])
            if score >= max_score:
                continue
            if token_id == EOS_ID:
                if can_end_grid(state):
                    suffixes[row_id].append((score, [EOS_ID]))
                continue
            if max_new_tokens <= 1:
                continue
            next_state = advance_grid_state(state, token_id)
            if next_state is not None:
                candidates[row_id].append((score, token_id, next_state))
    for row_id in candidates:
        candidates[row_id].sort(key=lambda item: item[0])

    while time.time() - start_time < window and time.time() < end_time:
        batch_tokens = []
        batch_scores = []
        next_states: list[GridState | None] = []
        num_alive_beams = 0
        for row_id in range(n):
            if not candidates[row_id]:
                batch_tokens.append(pad_id)
                batch_scores.append(1000.0)
                next_states.append(None)
                continue
            score, token_id, next_state = candidates[row_id].pop(0)
            batch_tokens.append(token_id)
            batch_scores.append(score)
            next_states.append(next_state)
            num_alive_beams += 1
        if num_alive_beams == 0:
            break
        outputs = model(
            input_ids=torch.tensor(
                batch_tokens,
                device=model.device,
                dtype=torch.long,
            ).view(-1, 1),
            position_ids=torch.full(
                (n, 1),
                pos,
                device=model.device,
            ),
            past_key_values=cache,
            return_dict=True,
            use_cache=True,
        )
        next_suffixes = turbo_dfs_legal(
            model,
            logits=outputs.logits[:, -1],
            max_new_tokens=max_new_tokens - 1,
            max_score=max_score,
            scores=batch_scores,
            pos=pos + 1,
            cache=outputs.past_key_values,
            start_time=start_time,
            end_time=end_time,
            window=window,
            states=next_states,
            pad_id=pad_id,
        )
        for batch_id, beams in next_suffixes.items():
            for score, suffix_tokens in beams:
                suffix_tokens.insert(0, batch_tokens[batch_id])
                suffixes[batch_id].append((score, suffix_tokens))
    return suffixes


def inference_turbo_dfs_legal(
    model: Any,
    prefix_tokens: list[list[int]],
    max_new_tokens: int,
    max_score: float,
    end_time: float,
    window: float,
) -> list[tuple[int, list[tuple[float, list[int]]]]]:
    """Run the legal-grid DFS over a list of token prefixes."""
    import torch

    input_ids = torch.tensor(
        prefix_tokens,
        device=model.device,
        dtype=torch.long,
    )
    outputs = model(
        input_ids=input_ids,
        return_dict=True,
        use_cache=True,
    )
    suffixes = turbo_dfs_legal(
        model,
        logits=outputs.logits[:, -1],
        max_new_tokens=max_new_tokens,
        max_score=max_score,
        scores=[0.0] * input_ids.size(0),
        pos=input_ids.size(1),
        cache=outputs.past_key_values,
        start_time=time.time(),
        end_time=end_time,
        window=window,
        states=[GridState() for _ in range(input_ids.size(0))],
    )
    return [
        (batch_id, sorted(beams, key=lambda item: item[0]))
        for batch_id, beams in suffixes.items()
    ]
