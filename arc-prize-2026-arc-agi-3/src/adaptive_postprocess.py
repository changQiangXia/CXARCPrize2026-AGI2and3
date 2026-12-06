"""CPU-only post-processing for ARC-AGI-3 action proposals.

The high-scoring Duck harness already contains no-op, fatal-transition, stale
state, batching, and priority-scheduler guards. This module intentionally adds a
separate, conservative policy layer for evidence-based batch control and
compute reallocation:

* shorten a model-proposed batch when the current state is looping;
* force a small exploration step after stagnation;
* lower the scheduler value of games that stop producing level progress;
* preserve recent-progress games and avoid hard-stopping them automatically.

The module is independent of the Kaggle runtime and does not touch game files.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence


@dataclass(frozen=True)
class TransitionSummary:
    """Compact result of one executed action or action batch."""

    state_before: str
    action: str
    state_after: str
    level: int
    levels_completed: int
    changed: bool
    actions: int = 1
    tokens: int = 0
    terminal: bool = False


@dataclass(frozen=True)
class PolicyDecision:
    """A recommendation for the harness; the harness remains authoritative."""

    action: str
    proposed_batch_size: int
    allowed_batch_size: int
    force_single_step: bool
    force_exploration: bool
    priority_multiplier: float
    reasons: tuple[str, ...]


def _action_name(action: object) -> str:
    if isinstance(action, str):
        return action.strip().upper()
    name = getattr(action, "name", None)
    return str(name or action).strip().upper()


def _progress(history: Sequence[TransitionSummary]) -> list[int]:
    events: list[int] = []
    for index, transition in enumerate(history):
        previous = history[index - 1] if index else None
        if transition.levels_completed > (
            previous.levels_completed if previous is not None else 0
        ):
            events.append(index)
    return events


def _repeat_cycle(history: Sequence[TransitionSummary], max_period: int = 4) -> int:
    """Return a detected state-cycle period, or zero when no cycle is proven."""
    states = [transition.state_after for transition in history[-2 * max_period :]]
    for period in range(1, max_period + 1):
        if len(states) < period * 2:
            continue
        if states[-period:] == states[-2 * period : -period]:
            return period
    return 0


def _known_noop(
    history: Sequence[TransitionSummary],
    current_state: str,
    action: str,
) -> bool:
    normalized = _action_name(action)
    return any(
        transition.state_before == current_state
        and _action_name(transition.action) == normalized
        and not transition.changed
        and transition.state_after == current_state
        for transition in history
    )


def _alternative_actions(
    history: Sequence[TransitionSummary],
    current_state: str,
    available_actions: Iterable[object],
    blocked_action: str,
) -> tuple[str, ...]:
    tried = {
        _action_name(transition.action)
        for transition in history
        if transition.state_before == current_state
    }
    alternatives: list[tuple[int, str]] = []
    seen: set[str] = set()
    blocked = _action_name(blocked_action)
    for action in available_actions:
        name = _action_name(action)
        if name in seen or name == blocked or name in {"RESET", "ACTION7", "UNDO"}:
            continue
        seen.add(name)
        alternatives.append((1 if name in tried else 0, name))
    alternatives.sort()
    return tuple(name for _, name in alternatives)


def recommend(
    history: Sequence[TransitionSummary],
    *,
    current_state: str,
    available_actions: Iterable[object],
    proposed_action: object,
    proposed_batch_size: int = 1,
    soft_stagnation_actions: int = 120,
    hard_stagnation_actions: int = 180,
    soft_stagnation_tokens: int = 80_000,
    hard_stagnation_tokens: int = 160_000,
    cycle_periods: tuple[int, ...] = (2, 3, 4),
) -> PolicyDecision:
    """Return a conservative adjustment for one model-proposed action batch.

    A hard stop is deliberately not returned. The caller should switch to a
    one-step exploration and reduce the game's priority instead; only the game
    runtime can decide that a level is truly unsolvable or that its budget is
    exhausted.
    """
    action = _action_name(proposed_action)
    batch_size = max(1, int(proposed_batch_size))
    reasons: list[str] = []
    force_single = False
    force_exploration = False
    priority_multiplier = 1.0

    if not history:
        return PolicyDecision(
            action=action,
            proposed_batch_size=batch_size,
            allowed_batch_size=batch_size,
            force_single_step=False,
            force_exploration=False,
            priority_multiplier=1.0,
            reasons=("no_history",),
        )

    if _known_noop(history, current_state, action):
        alternatives = _alternative_actions(
            history, current_state, available_actions, action
        )
        if alternatives:
            action = alternatives[0]
        reasons.append("known_noop")
        force_single = True
        force_exploration = True
        priority_multiplier *= 0.8

    cycle_period = _repeat_cycle(history)
    if cycle_period in cycle_periods:
        reasons.append(f"state_cycle_{cycle_period}")
        force_single = True
        force_exploration = True
        priority_multiplier *= 0.7

    progress_events = _progress(history)
    since_progress = (
        history[progress_events[-1] + 1 :] if progress_events else history
    )
    actions_since_progress = sum(max(0, event.actions) for event in since_progress)
    tokens_since_progress = sum(max(0, event.tokens) for event in since_progress)

    if (
        actions_since_progress >= hard_stagnation_actions
        or tokens_since_progress >= hard_stagnation_tokens
    ):
        reasons.append("hard_stagnation")
        force_single = True
        force_exploration = True
        priority_multiplier *= 0.4
    elif (
        actions_since_progress >= soft_stagnation_actions
        or tokens_since_progress >= soft_stagnation_tokens
    ):
        reasons.append("soft_stagnation")
        force_single = True
        force_exploration = True
        priority_multiplier *= 0.65

    allowed_batch_size = 1 if force_single else batch_size
    return PolicyDecision(
        action=action,
        proposed_batch_size=batch_size,
        allowed_batch_size=allowed_batch_size,
        force_single_step=force_single,
        force_exploration=force_exploration,
        priority_multiplier=round(priority_multiplier, 3),
        reasons=tuple(reasons or ("allow",)),
    )
