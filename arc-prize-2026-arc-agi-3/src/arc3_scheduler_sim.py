"""Offline scheduler simulation for the ARC-AGI-3 D-prime candidate.

The simulator replays *rates* measured from a completed run rather than model
responses. It is an E3 decision aid: it can validate handover timing,
starvation, and compute allocation, but it cannot prove a hidden-set score.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = ROOT / "remote_outputs" / "candidate_duck_dprime_v7"
DEFAULT_PUBLIC = ROOT / "research" / "public_audit_100.json"
DEFAULT_CONTEXT_BUDGET = (116 + 12) * 1024 - 12 * 1024 - 512
DEFAULT_TRIM_TARGET = DEFAULT_CONTEXT_BUDGET - 58 * 1024

D_PRIME = {
    "level_pow": 0.5,
    "eff_const": 300.0,
    "eff_pow": 2.5,
    "pace_pow": 0.4,
    "pace_ref": 30_000.0,
    "c_action": 0.1,
    "action_scale": 115.0,
    "c_token": 0.9,
    "token_scale": 225_000.0,
    "lin_floor": 0.1,
    "rel_pow": 0.5,
    "b1": 10.0,
    "b2": 14.0,
    "b3": 16.0,
}

FORM_D1 = {
    "level_pow": 0.2,
    "eff_const": 100.0,
    "pace_pow": 0.25,
    "pace_ref": 30_000.0,
    "token_scale": 124_000.0,
    "b1": 2.5,
    "b2": 3.5,
    "b3": 4.0,
}

BASE_TAIL_REMAINING = {
    total: (8.0,) * (total - 3) + (7.0, 5.0, 0.0)
    for total in range(6, 11)
}


@dataclass(frozen=True)
class GameProfile:
    """Measured service profile for one unfinished game."""

    game_id: str
    short_game_id: str
    total_levels: int
    level: int
    completed_levels: int
    actions_since_level: float
    tokens_since_level: float
    mean_completed_level_tokens: float
    action_rate: float
    token_rate: float
    context_growth_rate: float
    initial_context: float
    observed_max_context: float
    context_budget: float = DEFAULT_CONTEXT_BUDGET
    trim_target: float = DEFAULT_TRIM_TARGET


@dataclass(frozen=True)
class QueueEntry:
    game_id: str
    priority: float
    sequence: int
    unstarted: bool = False


@dataclass
class _GameState:
    profile: GameProfile
    context: float
    actions_added: float = 0.0
    tokens_added: float = 0.0
    active_seconds: float = 0.0
    admissions: int = 0
    trims: int = 0
    first_admitted_at: float | None = None

    @property
    def actions_at_level(self) -> float:
        return self.profile.actions_since_level + self.actions_added

    @property
    def tokens_at_level(self) -> float:
        return self.profile.tokens_since_level + self.tokens_added


def _load_jsonl(path: Path) -> Iterable[dict]:
    if not path.is_file():
        return
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def _request_prompt_metrics(path: Path) -> tuple[int, int, int]:
    first_prompt = 0
    max_prompt = 0
    responses = 0
    for row in _load_jsonl(path):
        if row.get("event") != "response":
            continue
        prompt = int((row.get("usage") or {}).get("prompt_tokens") or 0)
        if prompt > 0 and first_prompt == 0:
            first_prompt = prompt
        max_prompt = max(max_prompt, prompt)
        responses += 1
    return first_prompt, max_prompt, responses


def load_run_profiles(
    run_dir: Path,
    *,
    context_budget: float = DEFAULT_CONTEXT_BUDGET,
    trim_target: float = DEFAULT_TRIM_TARGET,
) -> list[GameProfile]:
    """Build profiles from benchmark, event, and request artifacts."""
    benchmark = json.loads((run_dir / "benchmark.json").read_text(encoding="utf-8"))
    profiles: list[GameProfile] = []
    for run in benchmark.get("game_runs", []):
        full_game_id = str(run["game_id"])
        short_game_id = full_game_id.split("-", 1)[0]
        completed_levels = int(run.get("levels_completed") or 0)
        total_levels = int(run.get("number_of_levels") or 0)
        if completed_levels >= total_levels:
            continue

        event_path = run_dir / "artifacts" / f"{full_game_id}_p0_events.jsonl"
        action_rows = [
            row
            for row in _load_jsonl(event_path)
            if row.get("type") == "action"
        ]
        history = list(run.get("history") or [])
        generated = [
            max(0, int(event.get("generated_tokens") or 0))
            for event in history
        ]
        if len(action_rows) != len(generated):
            raise ValueError(
                f"{full_game_id}: {len(action_rows)} action events but "
                f"{len(generated)} history rows"
            )

        actions_since_level = 0
        tokens_since_level = 0
        completed_level_tokens: list[float] = []
        for action, action_tokens in zip(action_rows, generated, strict=True):
            actions_since_level += 1
            tokens_since_level += action_tokens
            if action.get("level_completed"):
                completed_level_tokens.append(float(tokens_since_level))
                actions_since_level = 0
                tokens_since_level = 0

        times = [
            float(event.get("wallclock_seconds") or 0.0)
            for event in history
        ]
        active_seconds = (
            max(times) - min(times) if len(times) >= 2 else float(len(times))
        )
        active_seconds = max(1.0, active_seconds)
        total_generated = sum(generated)
        first_prompt, max_prompt, _responses = _request_prompt_metrics(
            run_dir / f"{full_game_id}_p0_requests.jsonl"
        )
        if first_prompt <= 0:
            first_prompt = max_prompt
        context_growth_rate = max(
            0.0,
            (max_prompt - first_prompt) / active_seconds,
        )

        profiles.append(
            GameProfile(
                game_id=full_game_id,
                short_game_id=short_game_id,
                total_levels=total_levels,
                level=max(1, min(total_levels, completed_levels + 1)),
                completed_levels=completed_levels,
                actions_since_level=float(actions_since_level),
                tokens_since_level=float(tokens_since_level),
                mean_completed_level_tokens=(
                    statistics.mean(completed_level_tokens)
                    if completed_level_tokens
                    else D_PRIME["pace_ref"]
                ),
                action_rate=max(0.001, len(action_rows) / active_seconds),
                token_rate=max(1.0, total_generated / active_seconds),
                context_growth_rate=context_growth_rate,
                initial_context=float(first_prompt or 1.0),
                observed_max_context=float(max_prompt),
                context_budget=float(context_budget),
                trim_target=float(trim_target),
            )
        )
    return sorted(profiles, key=lambda profile: profile.game_id)


def d_prime_value(
    *,
    level: int,
    actions: float,
    tokens: float,
    pace: float,
    total_levels: int,
    tail_fraction: float = 1.0,
) -> float:
    """Mirror the D-prime priority formula embedded in the candidate notebook."""
    level = max(1, int(level))
    total = max(1, int(total_levels))
    normalized_total = min(10, max(6, total))
    norm = 55.0 / (normalized_total * (normalized_total + 1.0) / 2.0)
    actions = max(0.0, float(actions))
    tokens = max(0.0, float(tokens))
    pace = max(0.0, float(pace))

    current = (1.0 + D_PRIME["level_pow"] * (level - 1)) * norm
    current *= (
        D_PRIME["eff_const"] / (D_PRIME["eff_const"] + actions)
    ) ** D_PRIME["eff_pow"]
    if pace > 0:
        current *= min(
            4.0,
            max(
                0.25,
                (D_PRIME["pace_ref"] / max(1.0, pace))
                ** D_PRIME["pace_pow"],
            ),
        )

    effective_pace = pace if pace > 0 else D_PRIME["pace_ref"]
    token_scale = D_PRIME["token_scale"]
    token_scale *= min(
        2.0,
        max(0.5, effective_pace / D_PRIME["pace_ref"]),
    ) ** D_PRIME["rel_pow"]
    floor = D_PRIME["lin_floor"]
    decay = (
        D_PRIME["c_action"]
        * max(floor, 1.0 - actions / D_PRIME["action_scale"])
        + D_PRIME["c_token"]
        * max(floor, 1.0 - tokens / token_scale)
    )
    remaining = max(0, total - level)
    continuation = (0.0, D_PRIME["b1"], D_PRIME["b2"], D_PRIME["b3"])[
        min(remaining, 3)
    ]
    return current * decay + continuation * min(
        1.0, max(0.0, float(tail_fraction))
    )


def form_d1_value(
    *,
    level: int,
    actions: float,
    tokens: float,
    pace: float,
    total_levels: int,
) -> float:
    """Mirror the cached public Form-D1 scheduler formula."""

    level = max(1, int(level))
    total = max(1, int(total_levels))
    normalized_total = min(10, max(6, total))
    norm = 55.0 / (normalized_total * (normalized_total + 1.0) / 2.0)
    actions = max(0.0, float(actions))
    tokens = max(0.0, float(tokens))
    pace = max(0.0, float(pace))
    value = math.exp(FORM_D1["level_pow"] * (level - 1)) * norm
    value *= 2.0 ** (-(actions / FORM_D1["eff_const"]))
    if pace > 0:
        value *= min(
            4.0,
            max(
                0.25,
                (FORM_D1["pace_ref"] / max(1.0, pace))
                ** FORM_D1["pace_pow"],
            ),
        )
    value *= 2.0 ** (-((tokens / FORM_D1["token_scale"]) ** 2))
    remaining = max(0, total - level)
    bonus = (
        0.0,
        FORM_D1["b1"],
        FORM_D1["b2"],
        FORM_D1["b3"],
    )[min(remaining, 3)]
    return value * (1.0 + bonus / 8.0)


def base_priority_value(
    *,
    level: int,
    actions: float,
    tokens: float,
    total_levels: int,
    tail_fraction: float = 1.0,
    level1_floor: bool = False,
    level1_floor_value: float = 250.0,
) -> float:
    """Mirror the frozen Franzen priority formula used by the base scheduler."""

    level = max(1, int(level))
    total = min(10, max(6, int(total_levels)))
    actions = max(0.0, float(actions))
    tokens = max(0.0, float(tokens))
    efficiency = (25.0 / (25.0 + actions)) ** 2
    current = level * efficiency
    current *= 55.0 / (total * (total + 1.0) / 2.0)
    tail_index = min(total, level) - 1
    tail = BASE_TAIL_REMAINING[total][tail_index]
    tail *= min(1.0, max(0.0, float(tail_fraction)))
    chance = (
        0.25 * 0.5 ** ((actions / 115.0) ** 2)
        + 0.75 * 0.5 ** ((tokens / 62_000.0) ** 2)
    )
    value = max(1.0, (current + tail) * chance * 100.0)
    if level1_floor and level == 1 and actions < 75:
        value = max(value, max(0.0, float(level1_floor_value)))
    return value


def _priority(
    state: _GameState,
    *,
    policy: str,
    now: float,
    horizon: float,
    level1_floor_value: float = 250.0,
) -> float:
    if policy in {"fcfs", "coverage_fcfs"}:
        return 0.0
    tail_fraction = max(0.0, min(1.0, (horizon - now) / (0.2 * horizon)))
    if policy in {"base", "level1_floor"}:
        return base_priority_value(
            level=state.profile.level,
            actions=state.actions_at_level,
            tokens=state.tokens_at_level,
            total_levels=state.profile.total_levels,
            tail_fraction=tail_fraction,
            level1_floor=policy == "level1_floor",
            level1_floor_value=level1_floor_value,
        )
    if policy == "form":
        return form_d1_value(
            level=state.profile.level,
            actions=state.actions_at_level,
            tokens=state.tokens_at_level,
            pace=state.profile.mean_completed_level_tokens,
            total_levels=state.profile.total_levels,
        )
    return d_prime_value(
        level=state.profile.level,
        actions=state.actions_at_level,
        tokens=state.tokens_at_level,
        pace=state.profile.mean_completed_level_tokens,
        total_levels=state.profile.total_levels,
        tail_fraction=tail_fraction,
    )


def _choose_waiting(
    waiting: list[QueueEntry],
    *,
    policy: str,
    priority: dict[str, float],
    coverage_complete: bool = True,
) -> QueueEntry:
    if (
        policy.startswith("coverage_")
        and not coverage_complete
        and any(entry.unstarted for entry in waiting)
    ):
        unstarted = [entry for entry in waiting if entry.unstarted]
        if policy == "coverage_fcfs":
            return min(unstarted, key=lambda entry: entry.sequence)
        return min(
            unstarted,
            key=lambda entry: (-priority[entry.game_id], entry.sequence),
        )
    if (
        policy in {"fcfs", "base_fresh", "form_fresh"}
        and any(entry.unstarted for entry in waiting)
    ):
        unstarted = [entry for entry in waiting if entry.unstarted]
        return min(unstarted, key=lambda entry: entry.sequence)
    if policy in {"fcfs", "coverage_fcfs"}:
        return min(waiting, key=lambda entry: entry.sequence)
    return min(waiting, key=lambda entry: (-priority[entry.game_id], entry.sequence))


def simulate_policy(
    profiles: list[GameProfile],
    *,
    policy: str,
    horizon_seconds: float,
    slots: int = 10,
    reference_concurrency: int = 10,
    slice_seconds: float | None = None,
    level1_floor_value: float = 250.0,
) -> dict:
    """Simulate gate admission and trim-triggered handovers.

    The model is not queried. Each game advances at its measured action/token
    rates while it owns a slot. Rates are shared only when simulated
    concurrency exceeds ``reference_concurrency``.
    """
    if policy not in {
        "fcfs",
        "dprime",
        "coverage_fcfs",
        "coverage_dprime",
        "base",
        "level1_floor",
        "base_fresh",
        "form",
        "form_fresh",
    }:
        raise ValueError(f"unknown policy: {policy}")
    if horizon_seconds <= 0:
        raise ValueError("horizon_seconds must be positive")
    if (
        policy.startswith("coverage_")
        and (slice_seconds is None or float(slice_seconds) <= 0)
    ):
        raise ValueError("coverage policies require positive slice_seconds")
    base_policy = {
        "coverage_dprime": "dprime",
        "coverage_fcfs": "fcfs",
        "base_fresh": "base",
        "form_fresh": "form",
    }.get(policy, policy)

    states = {
        profile.game_id: _GameState(
            profile=profile,
            context=profile.initial_context,
        )
        for profile in profiles
    }
    active: set[str] = set()
    waiting: list[QueueEntry] = [
        QueueEntry(
            game_id=profile.game_id,
            priority=float("inf"),
            sequence=index,
            unstarted=True,
        )
        for index, profile in enumerate(profiles)
    ]
    next_trim: dict[str, float] = {}
    next_slice_end: dict[str, float] = {}
    sequence = len(waiting)
    now = 0.0

    def active_scale() -> float:
        count = max(1, len(active))
        return min(1.0, reference_concurrency / count)

    def schedule_trim(game_id: str) -> None:
        profile = states[game_id].profile
        context = states[game_id].context
        if profile.context_growth_rate <= 0:
            next_trim.pop(game_id, None)
            return
        seconds = max(
            0.0,
            (profile.context_budget - context) / profile.context_growth_rate,
        )
        next_trim[game_id] = now + seconds

    def waiting_priority(entry: QueueEntry) -> float:
        if base_policy == "fcfs":
            return entry.priority
        state = states[entry.game_id]
        if entry.unstarted:
            tail_fraction = max(
                0.0, min(1.0, (horizon_seconds - now) / (0.2 * horizon_seconds))
            )
            if base_policy in {"base", "level1_floor"}:
                return base_priority_value(
                    level=1,
                    actions=0,
                    tokens=0,
                    total_levels=state.profile.total_levels,
                    tail_fraction=tail_fraction,
                    level1_floor=base_policy == "level1_floor",
                    level1_floor_value=level1_floor_value,
                )
            if base_policy == "form":
                return form_d1_value(
                    level=1,
                    actions=0,
                    tokens=0,
                    pace=0,
                    total_levels=state.profile.total_levels,
                )
            return d_prime_value(
                level=1,
                actions=0,
                tokens=0,
                pace=0,
                total_levels=state.profile.total_levels,
                tail_fraction=tail_fraction,
            )
        return _priority(
                state,
                policy=base_policy,
                now=now,
                horizon=horizon_seconds,
                level1_floor_value=level1_floor_value,
            )

    def admit() -> None:
        nonlocal sequence
        while len(active) < min(max(1, slots), len(states)) and waiting:
            priorities = {
                entry.game_id: waiting_priority(entry)
                for entry in waiting
            }
            coverage_complete = all(
                state.admissions > 0 for state in states.values()
            )
            entry = _choose_waiting(
                waiting,
                policy=policy,
                priority=priorities,
                coverage_complete=coverage_complete,
            )
            waiting.remove(entry)
            if entry.game_id in active:
                raise RuntimeError(f"already active: {entry.game_id}")
            state = states[entry.game_id]
            active.add(entry.game_id)
            state.admissions += 1
            if state.first_admitted_at is None:
                state.first_admitted_at = now
            schedule_trim(entry.game_id)
            if policy.startswith("coverage_") and slice_seconds is not None:
                next_slice_end[entry.game_id] = now + float(slice_seconds)
        sequence += 1

    # Initial jobs and later jobs use the same gate. With more games than slots,
    # unstarted jobs always precede a returning context-trimmed job.
    admit()
    while now < horizon_seconds and active:
        future_events = [
            value
            for mapping in (next_trim, next_slice_end)
            for value in mapping.values()
            if value > now
        ]
        next_event = min(future_events, default=float("inf"))
        stop = min(horizon_seconds, next_event)
        delta = max(0.0, stop - now)
        if delta > 0 and active:
            scale = active_scale()
            for game_id in active:
                state = states[game_id]
                profile = state.profile
                state.active_seconds += delta
                state.actions_added += profile.action_rate * scale * delta
                state.tokens_added += profile.token_rate * scale * delta
                state.context = min(
                    profile.context_budget,
                    state.context + profile.context_growth_rate * delta,
                )
            now = stop

        if now >= horizon_seconds:
            break

        due_trims = {
            game_id
            for game_id, trim_at in next_trim.items()
            if trim_at <= now + 1e-9
        }
        due_slices = {
            game_id
            for game_id, end_at in next_slice_end.items()
            if end_at <= now + 1e-9
        }
        released = due_trims | due_slices
        if not released:
            break
        for game_id in released:
            if game_id not in active:
                continue
            active.remove(game_id)
            next_trim.pop(game_id, None)
            next_slice_end.pop(game_id, None)
            state = states[game_id]
            if game_id in due_trims:
                state.trims += 1
                state.context = min(
                    state.profile.trim_target,
                    state.profile.context_budget,
                )
            waiting.append(
                QueueEntry(
                    game_id=game_id,
                    priority=_priority(
                        state,
                        policy=base_policy,
                        now=now,
                        horizon=horizon_seconds,
                        level1_floor_value=level1_floor_value,
                    ),
                    sequence=sequence,
                )
            )
            sequence += 1
        admit()

    per_game = []
    for state in states.values():
        per_game.append(
            {
                "game_id": state.profile.short_game_id,
                "level": state.profile.level,
                "active_seconds": state.active_seconds,
                "actions_added": state.actions_added,
                "tokens_added": state.tokens_added,
                "admissions": state.admissions,
                "trims": state.trims,
                "first_admitted_at": state.first_admitted_at,
                "actions_at_level": state.actions_at_level,
            }
        )
    active_seconds = [row["active_seconds"] for row in per_game]
    return {
        "policy": policy,
        "horizon_seconds": horizon_seconds,
        "slots": min(max(1, slots), len(states)),
        "games": len(states),
        "all_started": all(row["admissions"] > 0 for row in per_game),
        "total_active_seconds": sum(active_seconds),
        "total_actions": sum(row["actions_added"] for row in per_game),
        "total_tokens": sum(row["tokens_added"] for row in per_game),
        "handovers": sum(row["trims"] for row in per_game),
        "min_active_seconds": min(active_seconds, default=0.0),
        "max_active_seconds": max(active_seconds, default=0.0),
        "per_game": sorted(per_game, key=lambda row: row["game_id"]),
    }


class KaplanMeierByLevel:
    """Game-disjoint completion risk estimated from public action counts."""

    def __init__(self, records: list[dict], *, exclude_game: str | None = None):
        self._samples: dict[int, list[tuple[int, bool]]] = {}
        self._cache: dict[int, list[tuple[int, float]]] = {}
        for record in records:
            if exclude_game is not None and record.get("game_id") == exclude_game:
                continue
            completed = int(record.get("levels_completed") or 0)
            actions = list(record.get("agent_actions") or [])
            for level_index in range(min(len(actions), completed)):
                self._samples.setdefault(level_index, []).append(
                    (max(0, int(actions[level_index])), True)
                )
            if (
                completed < int(record.get("number_of_levels") or 0)
                and completed < len(actions)
            ):
                self._samples.setdefault(completed, []).append(
                    (max(0, int(actions[completed])), False)
                )

    def curve(self, level_index: int) -> list[tuple[int, float]]:
        if level_index in self._cache:
            return self._cache[level_index]
        samples = self._samples.get(level_index, [])
        survival = 1.0
        points: list[tuple[int, float]] = []
        for actions in sorted({actions for actions, _ in samples}):
            at_risk = sum(sample_actions >= actions for sample_actions, _ in samples)
            events = sum(
                sample_actions == actions and event
                for sample_actions, event in samples
            )
            if at_risk > 0 and events > 0:
                survival *= 1.0 - events / at_risk
            points.append((actions, 1.0 - survival))
        self._cache[level_index] = points
        return points

    def completed_by(self, level_index: int, actions: float) -> float:
        value = float(actions)
        probability = 0.0
        for threshold, point_probability in self.curve(level_index):
            if threshold > value:
                break
            probability = point_probability
        return probability


def public_records(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return list(payload.get("records") or [])


def annotate_projected_completion(
    simulation: dict,
    profiles: list[GameProfile],
    records: list[dict],
) -> dict:
    """Attach leave-one-game-out public completion-risk proxies."""
    by_short = {profile.short_game_id: profile for profile in profiles}
    estimators: dict[str, KaplanMeierByLevel] = {}
    for short_id in by_short:
        estimators[short_id] = KaplanMeierByLevel(records, exclude_game=short_id)
    rows = []
    for row in simulation["per_game"]:
        profile = by_short[row["game_id"]]
        action_count = (
            profile.actions_since_level + row["actions_added"]
        )
        probability = estimators[row["game_id"]].completed_by(
            profile.level - 1,
            action_count,
        )
        rows.append(
            {
                **row,
                "projected_current_level_completion_probability": probability,
            }
        )
    probabilities = [
        row["projected_current_level_completion_probability"] for row in rows
    ]
    return {
        **simulation,
        "projected_current_level_completions": sum(probabilities),
        "projected_current_level_coverage_p50": sum(
            probability >= 0.5 for probability in probabilities
        ),
        "per_game": rows,
    }


def run_report(
    run_dir: Path,
    public_path: Path,
    *,
    horizons: Iterable[float],
    slots: int,
    slice_seconds: float = 300.0,
) -> dict:
    profiles = load_run_profiles(run_dir)
    records = public_records(public_path)
    windows = {}
    for horizon in horizons:
        policies = {}
        for policy, policy_slots in (
            ("fcfs", slots),
            ("base", slots),
            ("level1_floor", slots),
            ("dprime", slots),
            ("full_concurrency", len(profiles)),
            ("coverage_fcfs", slots),
            ("coverage_dprime", slots),
        ):
            base_policy = (
                policy.removeprefix("coverage_")
                if policy.startswith("coverage_")
                else policy
            )
            simulated = simulate_policy(
                profiles,
                policy=(
                    "fcfs"
                    if policy == "full_concurrency"
                    else policy
                ),
                horizon_seconds=float(horizon),
                slots=policy_slots,
                slice_seconds=(
                    slice_seconds
                    if policy.startswith("coverage_")
                    else None
                ),
            )
            simulated["policy"] = policy
            simulated["base_policy"] = (
                "fcfs" if policy == "full_concurrency" else base_policy
            )
            if policy.startswith("coverage_"):
                simulated["slice_seconds"] = float(slice_seconds)
            policies[policy] = annotate_projected_completion(
                simulated,
                profiles,
                records,
            )
        windows[str(int(horizon))] = policies
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "evidence_tier": "E3 event-rate simulation",
        "limitation": (
            "Projected current-level completion uses leave-one-game-out Kaplan-"
            "Meier curves from public action counts. It is a scheduling proxy, "
            "not the production model's predicted RHAE."
        ),
        "run_dir": str(run_dir.resolve()),
        "context_budget": DEFAULT_CONTEXT_BUDGET,
        "trim_target": DEFAULT_TRIM_TARGET,
        "slots": slots,
        "coverage_slice_seconds": float(slice_seconds),
        "profiles": [
            {
                **profile.__dict__,
            }
            for profile in profiles
        ],
        "windows": windows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--public", type=Path, default=DEFAULT_PUBLIC)
    parser.add_argument(
        "--horizons",
        type=float,
        nargs="+",
        default=[600, 1200, 2400],
    )
    parser.add_argument("--slots", type=int, default=10)
    parser.add_argument("--slice-seconds", type=float, default=300.0)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run_report(
        args.run_dir,
        args.public,
        horizons=args.horizons,
        slots=args.slots,
        slice_seconds=args.slice_seconds,
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2) + "\n",
            encoding="utf-8",
        )
    for horizon, policies in report["windows"].items():
        print(f"horizon={horizon}s")
        for name, result in policies.items():
            print(
                f"  {name:20s} starts={int(result['all_started'])} "
                f"trims={result['handovers']:3d} "
                f"projected_levels="
                f"{result['projected_current_level_completions']:.2f} "
                f"coverage@p50={result['projected_current_level_coverage_p50']:2d} "
                f"min_active={result['min_active_seconds']:.0f}s"
            )
    if args.output:
        print("wrote", args.output)


if __name__ == "__main__":
    main()
