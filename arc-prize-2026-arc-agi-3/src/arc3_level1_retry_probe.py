"""One bounded level-1 retry plus hypothesis probing for ARC-AGI-3.

This module is designed to wrap the frozen Duck ``ToolAgent`` after the
solved-level-memory layer is installed. It preserves the trigger-only
hypothesis probe's later recovery checkpoints and adds one score-oriented
operator near the first-level decision fork:

* after the first eight actions of level 1, force a two-hypothesis comparison
  and one discriminating action;
* retry once only when that action is a no-op or changes HUD pixels only;
* retain the context-drain, persistent-cycle, and no-progress checkpoints
  behind the same two-probe-per-level cap.

At a checkpoint, the next model turn receives a compact decision-reset block
and may spend exactly one environment action before control returns to the
normal agent loop. The layer is fail-open during installation and fail-closed
when a checkpoint's one-action contract is violated.
"""

from __future__ import annotations

import json
import hashlib
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np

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
    return min(maximum, max(minimum, parsed))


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
    early_fork_enabled: bool = False
    early_fork_actions: int = 8
    early_fork_retry_after_failure: bool = True
    level1_retry_enabled: bool = True
    level1_retry_actions: int = 140
    level1_retry_staged_enabled: bool = False
    level1_retry_early_actions: int = 120
    level1_retry_stagnation_threshold: float = 0.25
    level1_retry_stagnation_window: int = 20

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
                140,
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
                8,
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
            early_fork_enabled=_as_bool(
                env.get("ARC3_HP_EARLY_FORK"),
                True,
            ),
            early_fork_actions=_as_int(
                env.get("ARC3_HP_EARLY_FORK_ACTIONS"),
                4,
                1,
            ),
            early_fork_retry_after_failure=_as_bool(
                env.get("ARC3_HP_EARLY_FORK_RETRY"),
                True,
            ),
            level1_retry_enabled=_as_bool(
                env.get("ARC3_HP_LEVEL1_RETRY"),
                True,
            ),
            level1_retry_actions=_as_int(
                env.get("ARC3_HP_LEVEL1_RETRY_ACTIONS"),
                100,
                1,
            ),
            level1_retry_staged_enabled=_as_bool(
                env.get("ARC3_HP_LEVEL1_RETRY_STAGED"),
                False,
            ),
            level1_retry_early_actions=_as_int(
                env.get("ARC3_HP_LEVEL1_RETRY_EARLY_ACTIONS"),
                120,
                1,
            ),
            level1_retry_stagnation_threshold=_as_float(
                env.get(
                    "ARC3_HP_LEVEL1_RETRY_STAGNATION_THRESHOLD"
                ),
                0.25,
                0.0,
                1.0,
            ),
            level1_retry_stagnation_window=_as_int(
                env.get("ARC3_HP_LEVEL1_RETRY_STAGNATION_WINDOW"),
                20,
                2,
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


def _grid_transition_effect(before: Any, after: Any) -> str:
    """Classify a settled frame diff using the staged-retry audit labels."""

    first = np.asarray(before, dtype=np.int16)
    second = np.asarray(after, dtype=np.int16)
    if first.shape != second.shape:
        return "shape_change"
    changed = first != second
    changed_count = int(changed.sum())
    if not changed_count:
        return "noop"
    border = np.zeros_like(changed, dtype=bool)
    border[0, :] = True
    border[-1, :] = True
    border[:, 0] = True
    border[:, -1] = True
    if not (changed & ~border).any():
        return "border_only"
    if changed_count > changed.size // 4:
        return "global_change"
    return "local_change"


def render_probe_prompt(
    reason: str,
    config: ProbeConfig,
    previous: dict[str, str] | None = None,
    evidence: str = "",
) -> str:
    """Render the compact, natural-language checkpoint instruction."""

    reason_text = {
        "context_drain": "Older context was just removed.",
        "no_progress": "This level has consumed many actions without completion.",
        "new_level": "A new level has just started.",
        "early_fork": (
            "Only a few level-1 actions have run. This is the earliest point "
            "where the goal interpretation can still be changed cheaply."
        ),
        "early_fork_retry": (
            "The previous early probe produced no gameplay-state change or "
            "changed HUD pixels only, so its goal hypothesis was not supported."
        ),
        "level1_retry": (
            "Level 1 has consumed its first-attempt budget without completion. "
            "Start one clean board attempt while retaining the failed goal as "
            "an explicit counterexample."
        ),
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
            (
                "Compare the two visible operator branches. Reject the branch "
                "whose expected gameplay change did not occur; do not reuse a "
                "HUD-only or no-op result as evidence that a goal is working."
                if str(reason).startswith("early_fork")
                else "Use the latest visible result to revise a contradicted "
                "hypothesis."
            ),
            (
                "For this checkpoint only, the next environment action MUST be "
                "RESET. Do not execute a different action."
                if reason == "level1_retry"
                else "Use the next action to discriminate or advance."
            ),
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
    early_fork_triggers: int = 0
    early_fork_retry_triggers: int = 0
    early_fork_retries_armed: int = 0
    level1_retry_triggers: int = 0
    level1_retry_stage_checks: int = 0
    level1_retry_stage_early_triggers: int = 0
    level1_retry_stage_fallbacks: int = 0
    level1_retry_stage_insufficient_history: int = 0
    level1_retry_stage_last_rate: float = 0.0
    level1_retry_action_blocks: int = 0
    level1_retry_resets_executed: int = 0
    level1_reset_visible_checks: int = 0
    level1_reset_visible_restores: int = 0
    level1_reset_visible_mismatches: int = 0
    level1_retry_followups_injected: int = 0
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
        self.pending_probe_reason: str | None = None
        self.pending_click_continuation = False
        self.current_evidence = ""
        self.current_evidence_summary: dict[str, Any] = {}
        self.last_action_signature = ""
        self.repeat_guard_armed = False
        self.cycle_streak = 0
        self.cycle_period = 0
        self.last_cycle_action_num = 0
        self.early_fork_done_this_level = False
        self.early_fork_retry_pending = False
        self.early_fork_retry_armed_this_level = False
        self.level1_retry_used = False
        self.level1_retry_stage_evaluated = False
        self.level1_retry_reset_executed = False
        self.level_start_visible_hash = ""
        self.retry_followup_pending = False
        self.recent_effects: list[str] = []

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
        self.early_fork_done_this_level = False
        self.early_fork_retry_pending = False
        self.early_fork_retry_armed_this_level = False
        self.level1_retry_used = False
        self.level1_retry_stage_evaluated = False
        self.level1_retry_reset_executed = False
        self.level_start_visible_hash = ""
        self.retry_followup_pending = False
        self.status.last_level = self.current_level
        self.status.last_action_num = self.last_action_num

    def note_context_drain(self) -> None:
        if self.config.enabled and self.config.context_drain_enabled:
            self.context_drain_pending = True

    def note_visible_frame(self, grid: Any) -> None:
        """Record the level start and verify the visible RESET result."""

        if not self.config.level1_retry_enabled:
            return
        visible_hash = hashlib.blake2b(
            np.asarray(grid, dtype=np.int16).tobytes(),
            digest_size=12,
        ).hexdigest()
        if (
            self.current_level == 1
            and self.last_action_num == self.level_action_start
            and not self.level_start_visible_hash
        ):
            self.level_start_visible_hash = visible_hash
            self._write_status()
            return
        if self.level1_retry_reset_executed and self.level_start_visible_hash:
            self.status.level1_reset_visible_checks += 1
            if visible_hash == self.level_start_visible_hash:
                self.status.level1_reset_visible_restores += 1
            else:
                self.status.level1_reset_visible_mismatches += 1
            self._write_status()

    def _next_no_progress_threshold(self) -> int | None:
        if self.no_progress_probes_this_level >= self.config.max_probes_per_level:
            return None
        if self.no_progress_probes_this_level == 0:
            return self.level_action_start + self.config.no_progress_actions
        if self.config.repeat_actions <= 0:
            return None
        return (
            self.level_action_start
            + self.config.no_progress_actions
            + self.no_progress_probes_this_level * self.config.repeat_actions
        )

    def before_turn(
        self,
        summary: dict[str, Any] | None,
        *,
        cycle_period: int = 0,
        recent_effects: list[str] | None = None,
    ) -> str | None:
        """Start a model turn and return a checkpoint reason when due."""

        self.turn_active = False
        self.actions_remaining = 1
        self.pending_reason = None
        self.checkpoint_reason_this_turn = None
        if not self.config.enabled:
            return None
        if recent_effects is not None:
            self.recent_effects = [
                str(effect)
                for effect in recent_effects[
                    -self.config.level1_retry_stagnation_window :
                ]
            ]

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

        if (
            self.level1_retry_reset_executed
            and self.last_action_signature == "RESET"
        ):
            self.level_action_start = end_action_num
            self.probes_this_level = 0
            self.no_progress_probes_this_level = 0
            self.level1_retry_reset_executed = False
            self.retry_followup_pending = True

        try:
            summary_level = int(summary.get("level"))
        except (TypeError, ValueError):
            summary_level = self.current_level
        summary_level = max(1, summary_level)
        level_transition = bool(summary.get("level_transition"))

        if level_transition or summary_level != self.current_level:
            self._reset_level(summary_level, end_action_num)
            if self.config.new_level_enabled:
                reason = "new_level"
        else:
            next_threshold = self._next_no_progress_threshold()
            if (
                next_threshold is not None
                and end_action_num >= next_threshold
            ):
                reason = "no_progress"

        if (
            reason is None
            and self.config.early_fork_enabled
            and self.current_level == 1
            and self.probes_this_level < self.config.max_probes_per_level
        ):
            level_actions = max(
                0,
                end_action_num - self.level_action_start,
            )
            if (
                self.early_fork_retry_pending
                and self.config.early_fork_retry_after_failure
            ):
                reason = "early_fork_retry"
            elif (
                not self.early_fork_done_this_level
                and level_actions >= self.config.early_fork_actions
            ):
                reason = "early_fork"

        if (
            reason is None
            and self.config.level1_retry_enabled
            and self.current_level == 1
            and not self.level1_retry_used
        ):
            level_actions = max(
                0,
                end_action_num - self.level_action_start,
            )
            retry_due = False
            staged = (
                self.config.level1_retry_staged_enabled
                and self.config.level1_retry_early_actions
                < self.config.level1_retry_actions
            )
            if not staged:
                retry_due = (
                    level_actions >= self.config.level1_retry_actions
                )
            elif level_actions >= self.config.level1_retry_actions:
                retry_due = True
                if self.level1_retry_stage_evaluated:
                    self.status.level1_retry_stage_fallbacks += 1
            elif (
                not self.level1_retry_stage_evaluated
                and level_actions
                >= self.config.level1_retry_early_actions
            ):
                self.level1_retry_stage_evaluated = True
                window = self.recent_effects[
                    -self.config.level1_retry_stagnation_window :
                ]
                self.status.level1_retry_stage_checks += 1
                if (
                    len(window)
                    < self.config.level1_retry_stagnation_window
                ):
                    self.status.level1_retry_stage_insufficient_history += 1
                else:
                    rate = (
                        sum(
                            effect in {"noop", "border_only"}
                            for effect in window
                        )
                        / len(window)
                    )
                    self.status.level1_retry_stage_last_rate = rate
                    if (
                        rate
                        >= self.config.level1_retry_stagnation_threshold
                    ):
                        retry_due = True
                        self.status.level1_retry_stage_early_triggers += 1
            if retry_due:
                reason = "level1_retry"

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
        if (
            self.probes_this_level >= self.config.max_probes_per_level
            and reason != "level1_retry"
        ):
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
        elif reason == "new_level":
            self.status.new_level_triggers += 1
        elif reason == "early_fork":
            self.early_fork_done_this_level = True
            self.status.early_fork_triggers += 1
        elif reason == "early_fork_retry":
            self.early_fork_done_this_level = True
            self.early_fork_retry_pending = False
            self.status.early_fork_retry_triggers += 1
        elif reason == "level1_retry":
            self.level1_retry_used = True
            self.status.level1_retry_triggers += 1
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
        if self.pending_reason == "level1_retry":
            if count != 1 or _action_signature(actions[0]) != "RESET":
                self.status.level1_retry_action_blocks += 1
                self._write_status()
                raise ProbeConstraintError(
                    "the level-1 retry checkpoint requires exactly one RESET "
                    "action"
                )
            self.level1_retry_reset_executed = True
            self.status.level1_retry_resets_executed += 1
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
            self.pending_probe_reason = self.pending_reason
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

    def take_retry_followup(self) -> str | None:
        if not self.retry_followup_pending:
            return None
        self.retry_followup_pending = False
        checkpoint = self.last_checkpoint or {}
        goal = checkpoint.get("goal_hypothesis") or "unlabeled first-attempt goal"
        alternative = (
            checkpoint.get("alternative_hypothesis")
            or "not captured"
        )
        text = (
            "=== LEVEL-1 RETRY STARTED ===\n"
            "The visible board has been reset for a fresh level-1 attempt.\n"
            f"- Refuted or unsupported goal: {goal}\n"
            f"- Previous alternative: {alternative}\n"
            "Treat the failed interpretation as a counterexample. Re-observe "
            "the board, choose a materially different mechanic if evidence "
            "supports it, and do not replay the failed action pattern by habit."
        )
        self.status.level1_retry_followups_injected += 1
        self._write_status()
        return text[: self.config.max_prompt_chars]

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
        if (
            str(self.pending_probe_reason or "").startswith("early_fork")
            and self.config.early_fork_enabled
            and self.config.early_fork_retry_after_failure
            and effect in {"noop", "border_only"}
            and not self.early_fork_retry_armed_this_level
            and self.probes_this_level < self.config.max_probes_per_level
        ):
            self.early_fork_retry_pending = True
            self.early_fork_retry_armed_this_level = True
            self.status.early_fork_retries_armed += 1
        self.pending_click_continuation = False
        self.pending_probe_action = None
        self.pending_probe_reason = None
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
                "pending_probe_reason": self.pending_probe_reason,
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
                "early_fork_done_this_level": (
                    self.early_fork_done_this_level
                ),
                "early_fork_retry_pending": (
                    self.early_fork_retry_pending
                ),
                "early_fork_retry_armed_this_level": (
                    self.early_fork_retry_armed_this_level
                ),
                "level1_retry_used": self.level1_retry_used,
                "level1_retry_reset_executed": (
                    self.level1_retry_reset_executed
                ),
                "level_start_visible_hash": (
                    self.level_start_visible_hash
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
            current_frame = None
            history: list[Any] = []
            cycle_period = 0
            if frame_loader is not None and state_path is not None:
                try:
                    current_frame, history = frame_loader(state_path)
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
            if current_frame is not None:
                controller.note_visible_frame(current_frame.grid)
            recent_effects: list[str] = []
            if (
                config.level1_retry_staged_enabled
                and len(history) >= 2
            ):
                staged_history = history[
                    -(config.level1_retry_stagnation_window + 1) :
                ]
                for previous_entry, current_entry in zip(
                    staged_history,
                    staged_history[1:],
                ):
                    previous_staged_frame = getattr(
                        previous_entry,
                        "frame",
                        None,
                    )
                    current_staged_frame = getattr(
                        current_entry,
                        "frame",
                        None,
                    )
                    if (
                        previous_staged_frame is None
                        or current_staged_frame is None
                    ):
                        continue
                    previous_level = int(
                        getattr(previous_staged_frame, "level", 1) or 1
                    )
                    current_level = int(
                        getattr(current_staged_frame, "level", 1) or 1
                    )
                    recent_effects.append(
                        "level_completed"
                        if current_level > previous_level
                        else _grid_transition_effect(
                            previous_staged_frame.grid,
                            current_staged_frame.grid,
                        )
                    )
            reason = controller.before_turn(
                getattr(self, "_last_step_summary", None),
                cycle_period=cycle_period,
                recent_effects=recent_effects,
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
        try:
            followup = controller_for(self).take_retry_followup()
            if followup:
                prompt += "\n\n" + followup
                print("LEVEL1_RETRY follow-up injected", flush=True)
        except Exception as exc:
            print(
                f"LEVEL1_RETRY follow-up error ignored: {exc!r}",
                flush=True,
            )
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
