"""Trigger-only hypothesis review and one-action probing for ARC-AGI-3.

This module is designed to wrap the frozen Duck ``ToolAgent`` after the
solved-level-memory layer is installed. It adds a behavior only at two
observable checkpoints:

* immediately after a context drain;
* after a calibrated number of environment actions without a level change.

At a checkpoint, the next model turn receives a compact decision-reset block
and may spend exactly one environment action before control returns to the
normal agent loop. The layer is fail-open during installation and fail-closed
when a checkpoint's one-action contract is violated.
"""

from __future__ import annotations

import json
import math
import os
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

try:
    from .arc3_state_evidence import (
        EvidenceConfig,
        arbitrate_probe_modalities,
        detect_interior_cycle_period,
        render_action_effect_evidence,
        render_board_evidence,
        summarize_action_effects,
        summarize_board_evidence,
    )
except ImportError:  # Embedded top-level modules under /kaggle.
    from arc3_state_evidence import (
        EvidenceConfig,
        arbitrate_probe_modalities,
        detect_interior_cycle_period,
        render_action_effect_evidence,
        render_board_evidence,
        summarize_action_effects,
        summarize_board_evidence,
    )


HEADER = "=== DECISION RESET: UNCERTAINTY CHECKPOINT ==="
FOOTER = "=== END DECISION RESET ==="


class ProbeConstraintError(ValueError):
    """A model tried to exceed the one-action checkpoint contract."""


def _as_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() not in {"0", "false", "off", "no"}


def _as_int(value: Any, default: int, minimum: int) -> int:
    try:
        return max(minimum, int(value))
    except (TypeError, ValueError):
        return max(minimum, int(default))


def _as_float(
    value: Any,
    default: float,
    minimum: float,
    maximum: float,
) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = float(default)
    return max(minimum, min(maximum, parsed))


def _session_name_for_state(state_path: Path) -> str:
    """Derive a stable per-game telemetry name from the runtime state file."""

    path = Path(state_path)
    stem = path.stem
    runtime_suffix = "_tool_runtime_state"
    if stem.endswith(runtime_suffix):
        stem = stem[: -len(runtime_suffix)]
    candidate = re.sub(
        r"[^A-Za-z0-9_.-]+",
        "_",
        stem or path.parent.name or "session",
    ).strip("._")
    return candidate or "session"


@dataclass(frozen=True)
class ProbeConfig:
    enabled: bool = True
    no_progress_actions: int = 50
    repeat_actions: int = 180
    max_probes_per_level: int = 2
    context_drain_enabled: bool = True
    new_level_enabled: bool = False
    max_prompt_chars: int = 3_500
    carry_checkpoint: bool = True
    max_carry_chars: int = 250
    evidence_enabled: bool = True
    max_evidence_chars: int = 1_600
    repeat_guard_enabled: bool = True
    cycle_trigger_enabled: bool = True
    cycle_min_actions: int = 8
    cycle_confirmations: int = 4
    action_effects_enabled: bool = True
    action_effect_window: int = 32
    max_action_effect_chars: int = 420
    probe_feedback_enabled: bool = True
    adaptive_schedule_enabled: bool = False
    adaptive_early_actions: int = 60
    adaptive_window: int = 32
    adaptive_max_entropy: float = 0.45
    adaptive_min_bigram_repeat: float = 0.70

    @classmethod
    def from_env(
        cls,
        environ: dict[str, str] | None = None,
    ) -> "ProbeConfig":
        env = os.environ if environ is None else environ
        return cls(
            enabled=_as_bool(env.get("ARC3_HYPOTHESIS_PROBE"), True),
            no_progress_actions=_as_int(
                env.get("ARC3_HP_NO_PROGRESS_ACTIONS"),
                50,
                1,
            ),
            repeat_actions=_as_int(
                env.get("ARC3_HP_REPEAT_ACTIONS"),
                180,
                0,
            ),
            max_probes_per_level=_as_int(
                env.get("ARC3_HP_MAX_PER_LEVEL"),
                2,
                1,
            ),
            context_drain_enabled=_as_bool(
                env.get("ARC3_HP_CONTEXT_DRAIN"),
                True,
            ),
            new_level_enabled=_as_bool(
                env.get("ARC3_HP_NEW_LEVEL"),
                False,
            ),
            max_prompt_chars=_as_int(
                env.get("ARC3_HP_MAX_PROMPT_CHARS"),
                3_500,
                500,
            ),
            carry_checkpoint=_as_bool(
                env.get("ARC3_HP_CARRY_CHECKPOINT"),
                True,
            ),
            max_carry_chars=_as_int(
                env.get("ARC3_HP_MAX_CARRY_CHARS"),
                250,
                100,
            ),
            evidence_enabled=_as_bool(
                env.get("ARC3_HP_EVIDENCE"),
                True,
            ),
            max_evidence_chars=_as_int(
                env.get("ARC3_HP_MAX_EVIDENCE_CHARS"),
                1_600,
                200,
            ),
            repeat_guard_enabled=_as_bool(
                env.get("ARC3_HP_REPEAT_GUARD"),
                True,
            ),
            cycle_trigger_enabled=_as_bool(
                env.get("ARC3_HP_CYCLE_TRIGGER"),
                True,
            ),
            cycle_min_actions=_as_int(
                env.get("ARC3_HP_CYCLE_MIN_ACTIONS"),
                8,
                1,
            ),
            cycle_confirmations=_as_int(
                env.get("ARC3_HP_CYCLE_CONFIRMATIONS"),
                4,
                1,
            ),
            action_effects_enabled=_as_bool(
                env.get("ARC3_HP_ACTION_EFFECTS"),
                True,
            ),
            action_effect_window=_as_int(
                env.get("ARC3_HP_ACTION_EFFECT_WINDOW"),
                32,
                2,
            ),
            max_action_effect_chars=_as_int(
                env.get("ARC3_HP_MAX_ACTION_EFFECT_CHARS"),
                420,
                100,
            ),
            probe_feedback_enabled=_as_bool(
                env.get("ARC3_HP_PROBE_FEEDBACK"),
                True,
            ),
            adaptive_schedule_enabled=_as_bool(
                env.get("ARC3_HP_ADAPTIVE_SCHEDULE"),
                False,
            ),
            adaptive_early_actions=_as_int(
                env.get("ARC3_HP_ADAPTIVE_EARLY_ACTIONS"),
                60,
                1,
            ),
            adaptive_window=_as_int(
                env.get("ARC3_HP_ADAPTIVE_WINDOW"),
                32,
                4,
            ),
            adaptive_max_entropy=_as_float(
                env.get("ARC3_HP_ADAPTIVE_MAX_ENTROPY"),
                0.45,
                0.0,
                1.0,
            ),
            adaptive_min_bigram_repeat=_as_float(
                env.get("ARC3_HP_ADAPTIVE_MIN_BIGRAM_REPEAT"),
                0.70,
                0.0,
                1.0,
            ),
        )


def _field(text: str, label: str, max_chars: int) -> str:
    match = re.search(
        rf"(?im)^\s*(?:[-*]\s*)?(?:\d+[.)]\s*)?"
        rf"(?:\*\*|__)?{re.escape(label)}(?:\*\*|__)?"
        rf"\s*:\s*(?:\*\*|__)?\s*(.+?)\s*$",
        text or "",
    )
    if not match:
        return ""
    value = re.sub(r"(?:\*\*|__)\s*$", "", match.group(1).strip())
    return " ".join(value.split())[:max_chars]


def parse_checkpoint_text(
    text: str,
    config: ProbeConfig,
) -> dict[str, str]:
    """Extract the optional compact hypothesis record from model output."""

    return {
        "goal_hypothesis": _field(
            text,
            "Goal hypothesis",
            config.max_carry_chars,
        ),
        "alternative_hypothesis": _field(
            text,
            "Alternative hypothesis",
            config.max_carry_chars,
        ),
        "expected_observation": _field(
            text,
            "Expected observation",
            config.max_carry_chars,
        ),
        "discriminating_action": _field(
            text,
            "Discriminating action",
            config.max_carry_chars,
        ),
    }


def assistant_message_text(message: Any) -> str:
    if not isinstance(message, dict) or message.get("role") != "assistant":
        return ""
    parts = []
    for key in ("content", "reasoning", "reasoning_content"):
        value = message.get(key)
        if isinstance(value, str) and value.strip():
            parts.append(value)
    return "\n".join(parts)


def latest_assistant_text(messages: Any) -> str:
    """Return the newest assistant content/reasoning text, if any."""

    for message in reversed(messages or []):
        text = assistant_message_text(message)
        if text:
            return text
    return ""


def previous_assistant_ids(messages: Any) -> set[int]:
    return {
        id(message)
        for message in (messages or [])
        if isinstance(message, dict)
        and message.get("role") == "assistant"
    }


def latest_new_assistant_text(
    messages: Any,
    previous_ids: set[int],
) -> str:
    for message in reversed(messages or []):
        if id(message) in previous_ids:
            continue
        text = assistant_message_text(message)
        if text:
            return text
    return ""


def _action_signature(value: Any) -> str:
    if isinstance(value, dict):
        name = str(value.get("action") or value.get("name") or "").strip().upper()
        row = value.get("row")
        col = value.get("col")
        if name == "MOUSE" and row is not None and col is not None:
            return f"MOUSE({int(row)},{int(col)})"
        return name
    text = " ".join(str(value or "").split()).upper()
    match = re.fullmatch(
        r"(?:MOUSE|CLICK)\(\s*ROW\s*=\s*(-?\d+)\s*,\s*"
        r"COL\s*=\s*(-?\d+)\s*\)",
        text,
    )
    if match:
        return f"MOUSE({int(match.group(1))},{int(match.group(2))})"
    match = re.fullmatch(
        r"(?:MOUSE|CLICK)\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)",
        text,
    )
    if match:
        return f"MOUSE({int(match.group(1))},{int(match.group(2))})"
    return text


def summarize_action_pattern(
    actions: list[Any] | tuple[Any, ...] | None,
    *,
    window: int = 32,
    max_entropy: float = 0.45,
    min_bigram_repeat: float = 0.70,
) -> dict[str, Any]:
    """Summarize whether recent actions indicate a stale repeated plan."""

    normalized = [
        _action_signature(action)
        for action in (actions or [])
        if _action_signature(action)
    ][-max(4, int(window)) :]
    count = len(normalized)
    if count < 2:
        return {
            "actions": count,
            "unique_actions": count,
            "dominant_fraction": 1.0 if count else 0.0,
            "normalized_entropy": 0.0,
            "bigram_repeat_fraction": 0.0,
            "stagnant": False,
        }
    frequencies = Counter(normalized)
    probabilities = [value / count for value in frequencies.values()]
    entropy = -sum(
        probability * math.log2(probability)
        for probability in probabilities
    )
    normalization = math.log2(max(2, min(5, count)))
    normalized_entropy = entropy / normalization
    bigrams = list(zip(normalized, normalized[1:]))
    bigram_repeat_fraction = (
        1.0 - len(set(bigrams)) / len(bigrams) if bigrams else 0.0
    )
    stagnant = bool(
        normalized_entropy <= float(max_entropy)
        and bigram_repeat_fraction >= float(min_bigram_repeat)
    )
    return {
        "actions": count,
        "unique_actions": len(frequencies),
        "dominant_fraction": max(frequencies.values()) / count,
        "normalized_entropy": normalized_entropy,
        "bigram_repeat_fraction": bigram_repeat_fraction,
        "stagnant": stagnant,
    }


def render_action_pattern_evidence(pattern: dict[str, Any]) -> str:
    """Render compact action-pattern telemetry for an adaptive checkpoint."""

    if int(pattern.get("actions") or 0) < 2:
        return ""
    return (
        "Action-pattern evidence: "
        f"{int(pattern['actions'])} actions; "
        f"dominant={float(pattern['dominant_fraction']):.3f}; "
        f"bigram_repeat={float(pattern['bigram_repeat_fraction']):.3f}; "
        f"normalized_entropy={float(pattern['normalized_entropy']):.3f}; "
        f"early_stagnation={str(bool(pattern['stagnant'])).lower()}."
    )


def _repeat_guard_evidence(summary: dict[str, Any] | None) -> bool:
    summary = summary or {}
    return bool(
        summary.get("border_only")
        or int(summary.get("cycle_period") or 0) > 0
    )


def _mouse_signature_coordinate(signature: str) -> tuple[int, int] | None:
    match = re.fullmatch(
        r"MOUSE\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)",
        str(signature or "").upper(),
    )
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def render_probe_prompt(
    reason: str,
    config: ProbeConfig,
    previous: dict[str, str] | None = None,
    evidence: str = "",
) -> str:
    """Render the compact, natural-language checkpoint instruction."""

    reason_text = {
        "context_drain": "Older context was just removed.",
        "no_progress": (
            "This level has consumed many actions without completion; "
            "recent action repetition and low action diversity indicate "
            "that the current plan may be stale."
            if config.adaptive_schedule_enabled
            else (
                "This level has consumed many actions without completion."
            )
        ),
        "new_level": "A new level has just started.",
        "cycle": (
            "The same interior board state has recurred in a stable cycle "
            "over several turns."
        ),
    }.get(str(reason), "The controller requested a decision reset.")
    lines = [
        HEADER,
        reason_text,
    ]
    if evidence:
        lines.extend(["", evidence])
    if previous and config.carry_checkpoint and any(previous.values()):
        lines.extend(
            [
                "Previous checkpoint record from this level:",
                "- Goal hypothesis: "
                + (previous.get("goal_hypothesis") or "not captured"),
                "- Alternative hypothesis: "
                + (
                    previous.get("alternative_hypothesis")
                    or "not captured"
                ),
                "- Expected observation: "
                + (
                    previous.get("expected_observation")
                    or "not captured"
                ),
                "- Last probe result: "
                + (
                    (
                        f"{previous.get('last_probe_action')} -> "
                        f"{previous.get('last_probe_result')}"
                    )
                    if previous.get("last_probe_action")
                    else "no previous probe result"
                ),
                "Use the latest visible result to mark that hypothesis as "
                "supported or refuted before choosing another probe.",
            ]
        )
    lines.extend(
        [
            "Before calling `action`, write these four compact labeled lines:",
            "Goal hypothesis: what must become true to complete this level?",
            "Alternative hypothesis: one plausible competing mechanic.",
            "Expected observation: what the next action should visibly reveal.",
            "Discriminating action: the one action that best separates them.",
            "This checkpoint permits exactly ONE environment action.",
            "After that action returns, stop acting and re-ground on its result.",
            "Do not reset the game and do not execute a multi-action batch.",
            FOOTER,
        ]
    )
    text = "\n".join(lines)
    return text[: config.max_prompt_chars]


@dataclass
class ProbeStatus:
    triggers: int = 0
    context_drain_triggers: int = 0
    no_progress_triggers: int = 0
    new_level_triggers: int = 0
    cycle_observations: int = 0
    cycle_triggers: int = 0
    allowed_action_calls: int = 0
    blocked_batch_calls: int = 0
    checkpoints_captured: int = 0
    checkpoint_capture_failures: int = 0
    carry_prompts_injected: int = 0
    evidence_injected: int = 0
    evidence_failures: int = 0
    evidence_chars_total: int = 0
    max_evidence_chars_seen: int = 0
    action_effect_transitions_total: int = 0
    action_effect_chars_total: int = 0
    action_effect_failures: int = 0
    probe_results_recorded: int = 0
    probe_noops: int = 0
    probe_effective_actions: int = 0
    click_continuations_exposed: int = 0
    click_continuation_actions: int = 0
    click_continuation_noops: int = 0
    click_continuation_effective: int = 0
    probe_feedback_injected: int = 0
    repeat_guard_blocks: int = 0
    repeat_guard_overrides: int = 0
    adaptive_stagnation_checks: int = 0
    adaptive_early_triggers: int = 0
    adaptive_deferrals: int = 0
    last_reason: str | None = None
    last_level: int = 1
    last_action_num: int = 0


class HypothesisProbeController:
    """Pure state machine controlling checkpoint timing and action count."""

    def __init__(
        self,
        config: ProbeConfig | None = None,
        *,
        status_path: Path | None = None,
    ) -> None:
        self.config = config or ProbeConfig()
        self.status_path = Path(status_path) if status_path is not None else None
        self.status = ProbeStatus()
        self.current_level = 1
        self.level_action_start = 0
        self.last_action_num = 0
        self.probes_this_level = 0
        self.no_progress_probes_this_level = 0
        self.context_drain_pending = False
        self.turn_active = False
        self.actions_remaining = 1
        self.pending_reason: str | None = None
        self.checkpoint_reason_this_turn: str | None = None
        self.last_checkpoint: dict[str, str] | None = None
        self.pending_probe_action: str | None = None
        self.pending_click_continuation = False
        self.current_evidence = ""
        self.current_evidence_summary: dict[str, Any] = {}
        self.last_action_signature = ""
        self.repeat_guard_armed = False
        self.cycle_streak = 0
        self.cycle_period = 0
        self.last_cycle_action_num = 0
        self.current_action_pattern = summarize_action_pattern([])
        self.last_no_progress_trigger = 0
        self.last_no_progress_threshold_source: str | None = None

    def _reset_level(self, level: int, action_num: int) -> None:
        self.current_level = max(1, int(level))
        self.level_action_start = max(0, int(action_num))
        self.last_action_num = max(0, int(action_num))
        self.probes_this_level = 0
        self.no_progress_probes_this_level = 0
        self.last_checkpoint = None
        self.pending_probe_action = None
        self.cycle_streak = 0
        self.cycle_period = 0
        self.last_cycle_action_num = self.last_action_num
        self.current_action_pattern = summarize_action_pattern(
            [],
            window=self.config.adaptive_window,
            max_entropy=self.config.adaptive_max_entropy,
            min_bigram_repeat=self.config.adaptive_min_bigram_repeat,
        )
        self.last_no_progress_trigger = self.last_action_num
        self.last_no_progress_threshold_source = None
        self.status.last_level = self.current_level
        self.status.last_action_num = self.last_action_num

    def note_context_drain(self) -> None:
        if self.config.enabled and self.config.context_drain_enabled:
            self.context_drain_pending = True

    def _next_no_progress_threshold(self) -> int | None:
        if self.no_progress_probes_this_level >= self.config.max_probes_per_level:
            return None
        if self.no_progress_probes_this_level == 0:
            if (
                self.config.adaptive_schedule_enabled
                and self.current_action_pattern.get("stagnant") is True
            ):
                return (
                    self.level_action_start
                    + self.config.adaptive_early_actions
                )
            return self.level_action_start + self.config.no_progress_actions
        if self.config.repeat_actions <= 0:
            return None
        return self.last_no_progress_trigger + self.config.repeat_actions

    def before_turn(
        self,
        summary: dict[str, Any] | None,
        *,
        cycle_period: int = 0,
        action_sequence: list[Any] | tuple[Any, ...] | None = None,
    ) -> str | None:
        """Start a model turn and return a checkpoint reason when due."""

        self.turn_active = False
        self.actions_remaining = 1
        self.pending_reason = None
        self.checkpoint_reason_this_turn = None
        if not self.config.enabled:
            return None

        reason: str | None = None
        summary = summary or {}
        executed_actions = summary.get("executed_actions")
        if isinstance(executed_actions, list) and executed_actions:
            self.last_action_signature = _action_signature(executed_actions[-1])
        try:
            end_action_num = int(summary.get("end_action_num"))
        except (TypeError, ValueError):
            end_action_num = self.last_action_num
        end_action_num = max(self.last_action_num, end_action_num)
        self.last_action_num = end_action_num
        self.status.last_action_num = end_action_num

        try:
            summary_level = int(summary.get("level"))
        except (TypeError, ValueError):
            summary_level = self.current_level
        summary_level = max(1, summary_level)
        level_transition = bool(summary.get("level_transition"))
        self.current_action_pattern = summarize_action_pattern(
            action_sequence,
            window=self.config.adaptive_window,
            max_entropy=self.config.adaptive_max_entropy,
            min_bigram_repeat=self.config.adaptive_min_bigram_repeat,
        )

        if level_transition or summary_level != self.current_level:
            self._reset_level(summary_level, end_action_num)
            if self.config.new_level_enabled:
                reason = "new_level"
        else:
            if (
                self.config.adaptive_schedule_enabled
                and self.no_progress_probes_this_level == 0
            ):
                self.status.adaptive_stagnation_checks += 1
                early_threshold = (
                    self.level_action_start
                    + self.config.adaptive_early_actions
                )
                if (
                    end_action_num == early_threshold
                    and self.current_action_pattern.get("stagnant") is not True
                ):
                    self.status.adaptive_deferrals += 1
            next_threshold = self._next_no_progress_threshold()
            if (
                next_threshold is not None
                and end_action_num >= next_threshold
            ):
                reason = "no_progress"

        if (
            self.config.cycle_trigger_enabled
            and end_action_num != self.last_cycle_action_num
        ):
            observed_period = max(0, int(cycle_period or 0))
            if observed_period:
                self.status.cycle_observations += 1
            if observed_period and observed_period == self.cycle_period:
                self.cycle_streak += 1
            elif observed_period:
                self.cycle_streak = 1
                self.cycle_period = observed_period
            else:
                self.cycle_streak = 0
                self.cycle_period = 0
            if (
                reason is None
                and observed_period
                and self.cycle_streak >= self.config.cycle_confirmations
                and end_action_num - self.level_action_start
                >= self.config.cycle_min_actions
            ):
                reason = "cycle"
            self.last_cycle_action_num = end_action_num

        if self.context_drain_pending:
            reason = "context_drain"
        self.context_drain_pending = False

        if reason is None:
            return None
        if self.probes_this_level >= self.config.max_probes_per_level:
            return None

        self.probes_this_level += 1
        self.cycle_streak = 0
        self.cycle_period = 0
        self.turn_active = True
        self.pending_reason = reason
        self.checkpoint_reason_this_turn = reason
        self.repeat_guard_armed = False
        self.status.triggers += 1
        self.status.last_reason = reason
        if reason == "context_drain":
            self.status.context_drain_triggers += 1
        elif reason == "no_progress":
            self.status.no_progress_triggers += 1
            self.no_progress_probes_this_level += 1
            self.last_no_progress_trigger = end_action_num
            early_threshold = (
                self.level_action_start
                + self.config.adaptive_early_actions
            )
            fallback_threshold = (
                self.level_action_start
                + self.config.no_progress_actions
            )
            if (
                self.config.adaptive_schedule_enabled
                and self.no_progress_probes_this_level == 1
                and end_action_num < fallback_threshold
                and end_action_num >= early_threshold
                and self.current_action_pattern.get("stagnant") is True
            ):
                self.status.adaptive_early_triggers += 1
                self.last_no_progress_threshold_source = "adaptive_early"
            else:
                self.last_no_progress_threshold_source = "fallback"
        elif reason == "new_level":
            self.status.new_level_triggers += 1
        elif reason == "cycle":
            self.status.cycle_triggers += 1
        self._write_status()
        return reason

    def check_actions(self, actions: list[Any]) -> None:
        """Enforce the one-action checkpoint across the full model turn."""

        if not self.turn_active:
            return
        count = len(actions)
        if count < 1:
            raise ProbeConstraintError("checkpoint action list must not be empty")
        if (
            self.config.repeat_guard_enabled
            and self.actions_remaining == 1
            and self.last_action_signature
            and _repeat_guard_evidence(self.current_evidence_summary)
            and _action_signature(actions[0]) == self.last_action_signature
        ):
            if self.repeat_guard_armed:
                self.repeat_guard_armed = False
                self.status.repeat_guard_overrides += 1
                self._write_status()
            else:
                self.repeat_guard_armed = True
                self.status.repeat_guard_blocks += 1
                self._write_status()
                raise ProbeConstraintError(
                    "cycle/HUD-aware guard blocked an immediate repeat of "
                    f"{self.last_action_signature}; choose an alternate probe, "
                    "or call the identical action again to override"
                )
        elif _action_signature(actions[0]) != self.last_action_signature:
            self.repeat_guard_armed = False
        if self.actions_remaining <= 0:
            self.status.blocked_batch_calls += 1
            self._write_status()
            raise ProbeConstraintError(
                "decision-reset checkpoint already used its one environment action"
            )
        if count > self.actions_remaining:
            self.status.blocked_batch_calls += 1
            self._write_status()
            raise ProbeConstraintError(
                "decision-reset checkpoint permits exactly one environment action; "
                f"received {count}"
            )
        self.actions_remaining -= count
        self.status.allowed_action_calls += 1
        action_signature = _action_signature(actions[0])
        coordinate = _mouse_signature_coordinate(action_signature)
        reason = None
        if coordinate is not None:
            probe_candidates = (
                self.current_evidence_summary.get("probe_candidates") or {}
            )
            reason = (
                probe_candidates.get("coordinate_probe_reasons") or {}
            ).get(f"{coordinate[0]},{coordinate[1]}")
        self.pending_click_continuation = (
            reason
            in {
                "repeat click target",
                "unique same-shape successor",
                "follow last click",
            }
        )
        if self.pending_click_continuation:
            self.status.click_continuation_actions += 1
        if self.config.probe_feedback_enabled:
            self.pending_probe_action = action_signature
        self._write_status()

    def render_prompt(self, reason: str) -> str:
        if (
            self.config.carry_checkpoint
            and self.last_checkpoint
            and any(self.last_checkpoint.values())
        ):
            self.status.carry_prompts_injected += 1
            if self.last_checkpoint.get("last_probe_action"):
                self.status.probe_feedback_injected += 1
            self._write_status()
        return render_probe_prompt(
            reason,
            self.config,
            previous=self.last_checkpoint,
            evidence=self.current_evidence,
        )

    def set_evidence(
        self,
        evidence: str,
        summary: dict[str, Any] | None = None,
    ) -> None:
        self.current_evidence = str(evidence or "").strip()
        self.current_evidence_summary = dict(summary or {})
        if self.current_evidence:
            self.status.evidence_injected += 1
            self.status.evidence_chars_total += len(self.current_evidence)
            self.status.max_evidence_chars_seen = max(
                self.status.max_evidence_chars_seen,
                len(self.current_evidence),
            )
        probe_candidates = (
            (summary or {}).get("probe_candidates") or {}
        )
        coordinate_reasons = (
            probe_candidates.get("coordinate_probe_reasons") or {}
        )
        click_reason = next(
            (
                reason
                for reason in coordinate_reasons.values()
                if reason
                in {
                    "repeat click target",
                    "unique same-shape successor",
                    "follow last click",
                }
            ),
            None,
        )
        if click_reason:
            coordinate = next(
                (
                    coordinate
                    for coordinate, reason in coordinate_reasons.items()
                    if reason == click_reason
                ),
                "",
            )
            key = (
                coordinate,
                click_reason,
                self.current_level,
                self.last_action_num,
            )
            if key != getattr(
                self,
                "_last_click_continuation_key",
                None,
            ):
                self.status.click_continuations_exposed += 1
                self._last_click_continuation_key = key
        else:
            self._last_click_continuation_key = None
        self._write_status()

    def note_evidence_failure(self) -> None:
        self.status.evidence_failures += 1
        self._write_status()

    def record_probe_observation(self, summary: dict[str, Any] | None) -> None:
        """Attach the visible outcome of the previous checkpoint probe."""

        if not self.config.probe_feedback_enabled or not self.pending_probe_action:
            return
        summary = summary or {}
        effect = str(summary.get("effect") or "unknown")
        delta = summary.get("dominant_delta_rc")
        if delta and self.pending_probe_action in {
            "UP",
            "DOWN",
            "LEFT",
            "RIGHT",
        }:
            result = f"{effect} delta(r,c)={delta}"
        else:
            result = effect
        if self.last_checkpoint is None:
            self.last_checkpoint = {}
        self.last_checkpoint["last_probe_action"] = self.pending_probe_action
        self.last_checkpoint["last_probe_result"] = result
        self.status.probe_results_recorded += 1
        if effect == "noop":
            self.status.probe_noops += 1
            if self.pending_click_continuation:
                self.status.click_continuation_noops += 1
        elif effect not in {"unknown", "border_only"}:
            self.status.probe_effective_actions += 1
            if self.pending_click_continuation:
                self.status.click_continuation_effective += 1
        self.pending_click_continuation = False
        self.pending_probe_action = None
        self._write_status()

    def note_action_effect_failure(self) -> None:
        self.status.action_effect_failures += 1
        self._write_status()

    def record_action_effect_evidence(
        self,
        summary: dict[str, Any],
        rendered: str,
    ) -> None:
        self.status.action_effect_transitions_total += int(
            summary.get("observed_transitions") or 0
        )
        self.status.action_effect_chars_total += len(rendered)
        self._write_status()

    def capture_checkpoint_text(self, text: str) -> bool:
        """Persist the latest compact checkpoint record for the next probe."""

        if not self.checkpoint_reason_this_turn:
            return False
        record = parse_checkpoint_text(text, self.config)
        has_hypotheses = bool(
            record["goal_hypothesis"]
            or record["alternative_hypothesis"]
        )
        if has_hypotheses:
            self.last_checkpoint = record
            self.status.checkpoints_captured += 1
        else:
            self.status.checkpoint_capture_failures += 1
        self.checkpoint_reason_this_turn = None
        self._write_status()
        return has_hypotheses

    def _write_status(self) -> None:
        if self.status_path is None:
            return
        payload = {
            "installed": True,
            "enabled": self.config.enabled,
            "config": asdict(self.config),
            "metrics": asdict(self.status),
            "state": {
                "current_level": self.current_level,
                "level_action_start": self.level_action_start,
                "probes_this_level": self.probes_this_level,
                "no_progress_probes_this_level": (
                    self.no_progress_probes_this_level
                ),
                "context_drain_pending": self.context_drain_pending,
                "turn_active": self.turn_active,
                "actions_remaining": self.actions_remaining,
                "pending_reason": self.pending_reason,
                "last_checkpoint": self.last_checkpoint,
                "pending_probe_action": self.pending_probe_action,
                "pending_click_continuation": (
                    self.pending_click_continuation
                ),
                "current_evidence": self.current_evidence,
                "current_evidence_summary": self.current_evidence_summary,
                "last_action_signature": self.last_action_signature,
                "repeat_guard_armed": self.repeat_guard_armed,
                "cycle_streak": self.cycle_streak,
                "cycle_period": self.cycle_period,
                "last_cycle_action_num": self.last_cycle_action_num,
                "current_action_pattern": self.current_action_pattern,
                "last_no_progress_trigger": self.last_no_progress_trigger,
                "last_no_progress_threshold_source": (
                    self.last_no_progress_threshold_source
                ),
            },
        }
        self.status_path.parent.mkdir(parents=True, exist_ok=True)
        self.status_path.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )


def install_hypothesis_probe(
    tool_agent_cls: type,
    *,
    config: ProbeConfig | None = None,
    strict: bool = False,
    status_path: Path | None = None,
    status_dir: Path | None = None,
    frame_loader: Callable[[Path], tuple[Any, list[Any]]] | None = None,
) -> dict[str, Any]:
    """Wrap a frozen Duck ``ToolAgent`` with trigger-only probe behavior."""

    config = config or ProbeConfig.from_env()
    if not config.enabled:
        return {
            "installed": False,
            "enabled": False,
            "reason": "disabled_by_config",
        }

    required = (
        "analyze",
        "_build_user_prompt",
        "_ensure_session",
        "_note_history_evicted",
        "_normalize_python_actions",
    )
    missing = [
        name
        for name in required
        if not callable(getattr(tool_agent_cls, name, None))
    ]
    if missing:
        result = {
            "installed": False,
            "enabled": True,
            "reason": "missing_hooks: " + ", ".join(missing),
        }
        if strict:
            raise RuntimeError(result["reason"])
        return result
    if getattr(tool_agent_cls, "_hypothesis_probe_installed", False):
        return {
            "installed": True,
            "enabled": True,
            "reason": "already_installed",
        }

    original_analyze = tool_agent_cls.analyze
    original_user_prompt = tool_agent_cls._build_user_prompt
    original_evicted = tool_agent_cls._note_history_evicted
    original_normalize_actions = tool_agent_cls._normalize_python_actions

    def status_path_for(state_path: Path | None) -> Path | None:
        if status_dir is None:
            return status_path
        if state_path is None:
            return Path(status_dir) / "session.json"
        return Path(status_dir) / (
            f"{_session_name_for_state(state_path)}.json"
        )

    def controller_for(
        agent: Any,
        state_path: Path | None = None,
    ) -> HypothesisProbeController:
        controller = getattr(agent, "_hip_controller", None)
        runtime_key = (
            str(Path(state_path).resolve())
            if state_path is not None
            else None
        )
        if (
            controller is None
            or (
                state_path is not None
                and getattr(agent, "_hip_runtime_key", None) != runtime_key
            )
        ):
            controller = HypothesisProbeController(
                config,
                status_path=status_path_for(state_path),
            )
            agent._hip_controller = controller
            agent._hip_runtime_key = runtime_key
        return controller

    def analyze(self: Any, *args: Any, **kwargs: Any):
        runtime_dir: Path | None = None
        previous_ids = previous_assistant_ids(
            getattr(self, "_history_messages", []),
        )
        try:
            state_path = kwargs.get("state_path")
            if state_path is None and args:
                state_path = args[0]
            if state_path is not None:
                state_path = Path(state_path)
                ensure_session = getattr(self, "_ensure_session", None)
                if callable(ensure_session):
                    ensure_session(state_path)
                runtime_dir = state_path.parent
            valid_actions = kwargs.get("valid_actions")
            if valid_actions is None and len(args) >= 3:
                valid_actions = args[2]
            controller = controller_for(self, state_path)
            prompt_callable = getattr(
                self,
                "_build_user_prompt",
                None,
            )
            if (
                getattr(prompt_callable, "__func__", None)
                is not build_user_prompt
            ):
                # Earlier wrappers may bind an instance-level prompt method
                # during __init__. Rebind it after those wrappers have run so
                # checkpoint text is not silently bypassed.
                self._build_user_prompt = build_user_prompt.__get__(
                    self,
                    type(self),
                )
            current_frame = None
            history: list[Any] = []
            action_sequence: list[str] = []
            cycle_period = 0
            if frame_loader is not None and state_path is not None:
                try:
                    current_frame, history = frame_loader(state_path)
                    current_level = int(
                        getattr(current_frame, "level", 1) or 1
                    )
                    action_sequence = [
                        str(getattr(entry, "action", "") or "")
                        for entry in history
                        if getattr(entry, "frame", None) is not None
                        and int(
                            getattr(entry.frame, "level", current_level)
                            or current_level
                        )
                        == current_level
                    ]
                    recent_grids = [
                        entry.frame.grid
                        for entry in history
                        if getattr(entry, "frame", None) is not None
                    ][-8:]
                    if current_frame is not None:
                        cycle_period = detect_interior_cycle_period(
                            current_frame.grid,
                            recent_grids,
                            config=EvidenceConfig(
                                enabled=True,
                                max_chars=config.max_evidence_chars,
                                history_window=8,
                            ),
                        )
                except Exception as exc:
                    controller.note_evidence_failure()
                    print(
                        f"HYPOTHESIS_PROBE cycle detection error ignored: {exc!r}",
                        flush=True,
                    )
            reason = controller.before_turn(
                getattr(self, "_last_step_summary", None),
                cycle_period=cycle_period,
                action_sequence=action_sequence,
            )
            self._hip_pending_reason = reason
            controller.set_evidence("")
            if (
                (reason or controller.pending_probe_action)
                and config.evidence_enabled
                and current_frame is not None
            ):
                try:
                    recent = [
                        entry.frame.grid
                        for entry in history
                        if getattr(entry, "frame", None) is not None
                    ][-8:]
                    previous = recent[-2] if len(recent) >= 2 else None
                    recent_actions = [
                        str(getattr(entry, "action", "") or "")
                        for entry in history[-8:]
                        if getattr(entry, "frame", None) is not None
                    ]
                    effect_limit = (
                        config.max_action_effect_chars
                        if config.action_effects_enabled
                        else 0
                    )
                    board_limit = max(
                        200,
                        config.max_evidence_chars - effect_limit - 1,
                    )
                    summary = summarize_board_evidence(
                        current_frame.grid,
                        previous,
                        recent,
                        config=EvidenceConfig(
                            enabled=True,
                            max_chars=board_limit,
                            history_window=8,
                        ),
                        valid_actions=valid_actions,
                        last_action=controller.last_action_signature,
                        recent_actions=recent_actions,
                    )
                    action_effect_text = ""
                    if config.action_effects_enabled:
                        try:
                            window = history[
                                -config.action_effect_window :
                            ]
                            effect_entries = [
                                entry
                                for entry in window
                                if getattr(entry, "frame", None) is not None
                            ]
                            action_effects = summarize_action_effects(
                                [
                                    entry.frame.grid
                                    for entry in effect_entries
                                ],
                                [
                                    str(
                                        getattr(entry, "action", "") or ""
                                    )
                                    for entry in effect_entries
                                ],
                                valid_actions=valid_actions,
                            )
                            summary["action_effects"] = action_effects
                            arbitrate_probe_modalities(
                                summary,
                                action_effects,
                            )
                            action_effect_text = (
                                render_action_effect_evidence(
                                    action_effects,
                                    max_chars=config.max_action_effect_chars,
                                    include_probe_rank=False,
                                )
                            )
                            controller.record_action_effect_evidence(
                                action_effects,
                                action_effect_text,
                            )
                        except Exception as exc:
                            controller.note_action_effect_failure()
                            print(
                                "HYPOTHESIS_PROBE action-effect operator "
                                f"error ignored: {exc!r}",
                                flush=True,
                            )
                    controller.record_probe_observation(summary)
                    evidence_parts = [
                        render_board_evidence(
                            summary,
                            config=EvidenceConfig(
                                enabled=True,
                                max_chars=board_limit,
                                history_window=8,
                            ),
                        )
                    ]
                    if action_effect_text:
                        evidence_parts.append(action_effect_text)
                    if config.adaptive_schedule_enabled:
                        action_pattern_text = (
                            render_action_pattern_evidence(
                                controller.current_action_pattern
                            )
                        )
                        if action_pattern_text:
                            evidence_parts.append(action_pattern_text)
                    evidence_text = "\n".join(evidence_parts)[
                        : config.max_evidence_chars
                    ]
                    controller.set_evidence(
                        evidence_text,
                        summary,
                    )
                except Exception as exc:
                    controller.note_evidence_failure()
                    print(
                        f"HYPOTHESIS_PROBE evidence error ignored: {exc!r}",
                        flush=True,
                    )
        except Exception as exc:
            self._hip_pending_reason = None
            print(
                f"HYPOTHESIS_PROBE setup error (turn unchanged): {exc!r}",
                flush=True,
            )
        result = original_analyze(self, *args, **kwargs)
        try:
            controller = getattr(self, "_hip_controller", None)
            if (
                controller is not None
                and controller.checkpoint_reason_this_turn
            ):
                text = latest_new_assistant_text(
                    getattr(self, "_history_messages", []),
                    previous_ids,
                )
                if not controller.capture_checkpoint_text(text):
                    print(
                        "HYPOTHESIS_PROBE checkpoint text not captured",
                        flush=True,
                    )
        except Exception as exc:
            print(
                f"HYPOTHESIS_PROBE capture error ignored: {exc!r}",
                flush=True,
            )
        return result

    def build_user_prompt(self: Any, *args: Any, **kwargs: Any) -> str:
        prompt = original_user_prompt(self, *args, **kwargs)
        reason = getattr(self, "_hip_pending_reason", None)
        if reason:
            try:
                controller = controller_for(self)
                prompt += "\n\n" + controller.render_prompt(reason)
                print(
                    f"HYPOTHESIS_PROBE triggered reason={reason}",
                    flush=True,
                )
            except Exception as exc:
                print(
                    f"HYPOTHESIS_PROBE prompt error ignored: {exc!r}",
                    flush=True,
                )
            finally:
                self._hip_pending_reason = None
        return prompt

    def note_history_evicted(self: Any) -> None:
        original_evicted(self)
        try:
            controller_for(self).note_context_drain()
        except Exception as exc:
            print(
                f"HYPOTHESIS_PROBE context-drain error ignored: {exc!r}",
                flush=True,
            )

    def normalize_python_actions(self: Any, value: Any):
        normalized = original_normalize_actions(self, value)
        controller_for(self).check_actions(normalized)
        return normalized

    tool_agent_cls.analyze = analyze
    tool_agent_cls._build_user_prompt = build_user_prompt
    tool_agent_cls._note_history_evicted = note_history_evicted
    tool_agent_cls._normalize_python_actions = normalize_python_actions
    tool_agent_cls._hypothesis_probe_installed = True
    tool_agent_cls._hip_config = config
    if status_dir is not None:
        status_dir = Path(status_dir)
        status_dir.mkdir(parents=True, exist_ok=True)
    elif status_path is not None:
        HypothesisProbeController(config, status_path=status_path)._write_status()
    return {
        "installed": True,
        "enabled": True,
        "reason": "patched",
        "config": asdict(config),
        "status_path": str(status_path) if status_path is not None else None,
        "status_dir": str(status_dir) if status_dir is not None else None,
        "evidence_enabled": bool(config.evidence_enabled),
        "frame_loader": frame_loader is not None,
    }


def simulate_level_trigger_count(
    actions_per_level: list[int],
    levels_completed: int,
    *,
    config: ProbeConfig | None = None,
) -> dict[str, Any]:
    """Estimate no-progress triggers from a recorded per-level action vector."""

    config = config or ProbeConfig()
    triggers = 0
    crossed_completed = 0
    crossed_incomplete = 0
    for index, raw_count in enumerate(actions_per_level, start=1):
        count = max(0, int(raw_count))
        probes = 0
        due = config.no_progress_actions
        while due <= count and probes < config.max_probes_per_level:
            probes += 1
            if config.repeat_actions <= 0:
                break
            due += config.repeat_actions
        if probes:
            triggers += probes
            if index <= int(levels_completed):
                crossed_completed += probes
            else:
                crossed_incomplete += probes
    return {
        "triggers": triggers,
        "on_completed_levels": crossed_completed,
        "on_incomplete_levels": crossed_incomplete,
    }
