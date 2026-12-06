"""Per-agent adaptive context and image budgets for the ARC3 ToolAgent.

The controller changes only resource allocation. It never changes game
actions, scores progress as a hard stop, or raises into the agent path. Every
decision is bounded, hysteretic, and written to JSONL so a run can be audited.
"""

from __future__ import annotations

import contextvars
import json
import os
import re
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable


_ACTIVE_IMAGE_SCALE: contextvars.ContextVar[int | None] = contextvars.ContextVar(
    "arc3_active_image_scale",
    default=None,
)
_ACTIVE_DRAIN_TOKENS: contextvars.ContextVar[int | None] = contextvars.ContextVar(
    "arc3_active_drain_tokens",
    default=None,
)
_TELEMETRY_LOCK = threading.Lock()


def _env_bool(
    environ: dict[str, str],
    name: str,
    default: bool,
) -> bool:
    raw = str(environ.get(name, str(default))).strip().lower()
    return raw not in {"0", "false", "off", "no", "disabled"}


def _env_int(
    environ: dict[str, str],
    name: str,
    default: int,
    minimum: int,
) -> int:
    try:
        return max(minimum, int(environ.get(name, default)))
    except (TypeError, ValueError):
        return max(minimum, default)


def _env_float(
    environ: dict[str, str],
    name: str,
    default: float,
    minimum: float,
    maximum: float,
) -> float:
    try:
        value = float(environ.get(name, default))
    except (TypeError, ValueError):
        value = default
    return min(maximum, max(minimum, value))


@dataclass(frozen=True)
class AdaptiveContextConfig:
    enabled: bool = True
    min_budget_tokens: int = 65_536
    max_budget_tokens: int = 0
    initial_budget_tokens: int = 0
    step_tokens: int = 8_192
    min_drain_tokens: int = 24_576
    max_drain_tokens: int = 58_368
    drain_ratio: float = 0.49
    adjust_interval_turns: int = 2
    history_window: int = 8
    slow_tps_ratio: float = 0.72
    trim_rate_high: float = 0.50
    cache_hit_low: float = 0.50
    cache_hit_healthy: float = 0.70
    progress_token_horizon: int = 220_000
    progress_turn_horizon: int = 8
    deep_drain_tokens: int = 4_096
    image_min: int = 4
    image_max: int = 10
    image_initial: int = 10
    image_step: int = 2
    image_share_high: float = 0.17
    image_share_low: float = 0.10
    image_high_share_turns: int = 2
    image_downgrades_per_level: int = 2
    image_restore_cooldown_turns: int = 4
    max_budget_changes_per_level: int = 8

    @classmethod
    def from_env(
        cls,
        *,
        environ: dict[str, str] | None = None,
        base_budget_tokens: int = 0,
    ) -> "AdaptiveContextConfig":
        env = os.environ if environ is None else environ
        base = max(1_024, int(base_budget_tokens or 0))
        max_budget = _env_int(
            env,
            "ARC3_ADAPTIVE_CONTEXT_MAX_TOKENS",
            base or 114_688,
            1_024,
        )
        if base:
            max_budget = min(max_budget, base)
        min_budget = _env_int(
            env,
            "ARC3_ADAPTIVE_CONTEXT_MIN_TOKENS",
            65_536,
            1_024,
        )
        min_budget = min(min_budget, max_budget)
        initial = _env_int(
            env,
            "ARC3_ADAPTIVE_CONTEXT_INITIAL_TOKENS",
            0,
            0,
        )
        if initial <= 0:
            initial = min_budget + int((max_budget - min_budget) * 0.75)
        initial = min(max_budget, max(min_budget, initial))
        image_min = _env_int(
            env,
            "ARC3_ADAPTIVE_IMAGE_MIN_SCALE",
            4,
            1,
        )
        image_max = _env_int(
            env,
            "ARC3_ADAPTIVE_IMAGE_MAX_SCALE",
            10,
            image_min,
        )
        image_initial = _env_int(
            env,
            "ARC3_ADAPTIVE_IMAGE_INITIAL_SCALE",
            image_max,
            image_min,
        )
        image_initial = min(image_max, max(image_min, image_initial))
        return cls(
            enabled=_env_bool(env, "ARC3_ADAPTIVE_CONTEXT_BUDGET", True),
            min_budget_tokens=min_budget,
            max_budget_tokens=max_budget,
            initial_budget_tokens=initial,
            step_tokens=_env_int(
                env,
                "ARC3_ADAPTIVE_CONTEXT_STEP_TOKENS",
                8_192,
                512,
            ),
            min_drain_tokens=_env_int(
                env,
                "ARC3_ADAPTIVE_DRAIN_MIN_TOKENS",
                24_576,
                0,
            ),
            max_drain_tokens=_env_int(
                env,
                "ARC3_ADAPTIVE_DRAIN_MAX_TOKENS",
                58_368,
                0,
            ),
            drain_ratio=_env_float(
                env,
                "ARC3_ADAPTIVE_DRAIN_RATIO",
                0.49,
                0.0,
                0.60,
            ),
            adjust_interval_turns=_env_int(
                env,
                "ARC3_ADAPTIVE_CONTEXT_ADJUST_TURNS",
                2,
                1,
            ),
            history_window=_env_int(
                env,
                "ARC3_ADAPTIVE_CONTEXT_HISTORY_WINDOW",
                8,
                2,
            ),
            slow_tps_ratio=_env_float(
                env,
                "ARC3_ADAPTIVE_CONTEXT_SLOW_TPS_RATIO",
                0.72,
                0.1,
                1.0,
            ),
            trim_rate_high=_env_float(
                env,
                "ARC3_ADAPTIVE_CONTEXT_TRIM_RATE",
                0.50,
                0.1,
                1.0,
            ),
            cache_hit_low=_env_float(
                env,
                "ARC3_ADAPTIVE_CACHE_HIT_LOW",
                0.50,
                0.0,
                1.0,
            ),
            cache_hit_healthy=_env_float(
                env,
                "ARC3_ADAPTIVE_CACHE_HIT_HEALTHY",
                0.70,
                0.0,
                1.0,
            ),
            progress_token_horizon=_env_int(
                env,
                "ARC3_ADAPTIVE_CONTEXT_PROGRESS_TOKEN_HORIZON",
                220_000,
                10_000,
            ),
            progress_turn_horizon=_env_int(
                env,
                "ARC3_ADAPTIVE_CONTEXT_PROGRESS_TURN_HORIZON",
                8,
                2,
            ),
            deep_drain_tokens=_env_int(
                env,
                "ARC3_ADAPTIVE_CONTEXT_DEEP_DRAIN_TOKENS",
                4_096,
                0,
            ),
            image_min=image_min,
            image_max=image_max,
            image_initial=image_initial,
            image_step=_env_int(
                env,
                "ARC3_ADAPTIVE_IMAGE_STEP",
                2,
                1,
            ),
            image_share_high=_env_float(
                env,
                "ARC3_ADAPTIVE_IMAGE_SHARE_HIGH",
                0.17,
                0.05,
                0.95,
            ),
            image_share_low=_env_float(
                env,
                "ARC3_ADAPTIVE_IMAGE_SHARE_LOW",
                0.10,
                0.01,
                0.90,
            ),
            image_high_share_turns=_env_int(
                env,
                "ARC3_ADAPTIVE_IMAGE_HIGH_SHARE_TURNS",
                2,
                1,
            ),
            image_downgrades_per_level=_env_int(
                env,
                "ARC3_ADAPTIVE_IMAGE_DOWNGRADES_PER_LEVEL",
                2,
                0,
            ),
            image_restore_cooldown_turns=_env_int(
                env,
                "ARC3_ADAPTIVE_IMAGE_RESTORE_COOLDOWN_TURNS",
                4,
                1,
            ),
            max_budget_changes_per_level=_env_int(
                env,
                "ARC3_ADAPTIVE_MAX_BUDGET_CHANGES_PER_LEVEL",
                8,
                0,
            ),
        )


class AdaptiveContextController:
    """Bounded per-agent controller with hysteresis and telemetry."""

    def __init__(self, config: AdaptiveContextConfig):
        self.config = config
        self.budget_tokens = config.initial_budget_tokens
        self.image_scale = config.image_initial
        self.turns = 0
        self.tokens_since_progress = 0
        self.turns_since_progress = 0
        self.last_level: int | None = None
        self.last_tokens = 0
        self.last_tps: float | None = None
        self.ema_tps: float | None = None
        self.cache_hit_ema: float | None = None
        self.last_used_tokens = 0
        self.image_share_ema: float | None = None
        self.high_image_share_streak = 0
        self.image_downgrades_since_progress = 0
        self.last_image_downgrade_turn = -1_000_000
        self.trim_events = 0
        self.trim_attempts = 0
        self.recent_trims: deque[bool] = deque(
            maxlen=config.history_window
        )
        self.last_adjust_turn = -config.adjust_interval_turns
        self.last_reason = "initial"
        self.last_adjustment_turn: int | None = None
        self.budget_changes_since_progress = 0

    def _trim_rate(self) -> float:
        if not self.recent_trims:
            return 0.0
        return sum(self.recent_trims) / len(self.recent_trims)

    def drain_tokens(self) -> int:
        """Scale hysteresis with the current budget instead of using 58k always."""

        proportional = int(self.budget_tokens * self.config.drain_ratio)
        return min(
            self.config.max_drain_tokens,
            max(self.config.min_drain_tokens, proportional),
        )

    def _set_budget(self, value: int, reason: str, *, force: bool = False) -> bool:
        clipped = min(
            self.config.max_budget_tokens,
            max(self.config.min_budget_tokens, int(value)),
        )
        if clipped == self.budget_tokens:
            return False
        if (
            reason != "level_progress_keep_context"
            and self.budget_changes_since_progress
            >= self.config.max_budget_changes_per_level
        ):
            return False
        if (
            not force
            and self.turns - self.last_adjust_turn
            < self.config.adjust_interval_turns
        ):
            return False
        self.budget_tokens = clipped
        self.last_adjust_turn = self.turns
        self.last_adjustment_turn = self.turns
        self.last_reason = reason
        if reason == "level_progress_keep_context":
            self.budget_changes_since_progress = 0
        else:
            self.budget_changes_since_progress += 1
        return True

    def _set_image_scale(self, value: int, reason: str) -> bool:
        clipped = min(
            self.config.image_max,
            max(self.config.image_min, int(value)),
        )
        if clipped == self.image_scale:
            return False
        self.image_scale = clipped
        self.last_reason = reason
        return True

    def prepare_trim(self, used_tokens: int) -> tuple[int, int]:
        """Return the budget and extra drain to use for this trim."""

        self.last_used_tokens = max(0, int(used_tokens))
        pressure = (
            self.last_used_tokens / max(1, self.budget_tokens)
            if self.budget_tokens
            else 0.0
        )
        trim_rate = self._trim_rate()
        if (
            pressure > 0.96
            and trim_rate < self.config.trim_rate_high
            and self.budget_tokens < self.config.max_budget_tokens
        ):
            proposed = min(
                self.config.max_budget_tokens,
                self.last_used_tokens + self.config.step_tokens,
            )
            self._set_budget(proposed, "preempt_avoid_trim", force=True)
        extra_drain = 0
        if (
            pressure >= 0.98
            or trim_rate >= self.config.trim_rate_high
        ):
            extra_drain = self.config.deep_drain_tokens
        if (
            extra_drain
            and self.image_scale > self.config.image_min
            and trim_rate >= self.config.trim_rate_high
        ):
            self._set_image_scale(
                self.image_scale - self.config.image_step,
                "image_budget_under_context_pressure",
            )
        return self.budget_tokens, extra_drain

    def observe_prompt(self, *, prompt_tokens: int, image_tokens: int) -> bool:
        """Use real prompt/image accounting to select the next image scale."""

        prompt_tokens = max(0, int(prompt_tokens))
        image_tokens = max(0, int(image_tokens))
        if prompt_tokens <= 0:
            return False
        share = min(1.0, image_tokens / prompt_tokens)
        self.image_share_ema = (
            share
            if self.image_share_ema is None
            else 0.75 * self.image_share_ema + 0.25 * share
        )
        if share >= self.config.image_share_high:
            self.high_image_share_streak += 1
        else:
            self.high_image_share_streak = 0
        pressure = prompt_tokens / max(1, self.budget_tokens)
        if (
            share < self.config.image_share_low
            and pressure < 0.75
            and not any(self.recent_trims)
            and self.image_scale < self.config.image_max
            and self.turns - self.last_image_downgrade_turn
            >= self.config.image_restore_cooldown_turns
        ):
            return self._set_image_scale(
                self.image_scale + self.config.image_step,
                "low_image_share_restore_scale",
            )
        if share < self.config.image_share_high:
            return False
        evidence = (
            share >= max(0.20, self.config.image_share_high + 0.03)
            or pressure >= 0.90
            or self._trim_rate() >= self.config.trim_rate_high
            or self.high_image_share_streak
            >= self.config.image_high_share_turns
        )
        if (
            evidence
            and self.image_scale > self.config.image_min
            and self.image_downgrades_since_progress
            < self.config.image_downgrades_per_level
        ):
            changed = self._set_image_scale(
                self.image_scale - self.config.image_step,
                "high_image_share_reduce_scale",
            )
            if changed:
                self.image_downgrades_since_progress += 1
                self.high_image_share_streak = 0
                self.last_image_downgrade_turn = self.turns
            return changed
        return False

    def observe_usage(
        self,
        *,
        prompt_tokens: int,
        cached_tokens: int,
    ) -> None:
        """Track prefix-cache health from served request usage."""

        prompt_tokens = max(0, int(prompt_tokens))
        cached_tokens = max(0, int(cached_tokens))
        if prompt_tokens <= 0:
            return
        ratio = min(1.0, cached_tokens / prompt_tokens)
        self.cache_hit_ema = (
            ratio
            if self.cache_hit_ema is None
            else 0.75 * self.cache_hit_ema + 0.25 * ratio
        )

    def record_trim(self, *, did_trim: bool = True) -> None:
        self.trim_attempts += 1
        if did_trim:
            self.trim_events += 1
        self.recent_trims.append(bool(did_trim))

    def observe_turn(
        self,
        *,
        generated_tokens: int,
        elapsed_seconds: float,
        level: int | None,
        level_transition: bool,
        action_num: int | None,
    ) -> dict[str, Any]:
        self.turns += 1
        total_tokens = max(0, int(generated_tokens))
        delta_tokens = max(0, total_tokens - self.last_tokens)
        self.last_tokens = total_tokens
        elapsed = max(0.001, float(elapsed_seconds))
        tps = delta_tokens / elapsed if delta_tokens else 0.0
        previous_ema = self.ema_tps
        if delta_tokens:
            self.last_tps = tps
            self.ema_tps = (
                tps
                if previous_ema is None
                else 0.75 * previous_ema + 0.25 * tps
            )
        tps_ratio = (
            tps / previous_ema
            if previous_ema and previous_ema > 0 and tps
            else 1.0
        )
        current_level = int(level) if level is not None else None
        progressed = bool(level_transition)
        if (
            current_level is not None
            and self.last_level is not None
            and current_level > self.last_level
        ):
            progressed = True
        if progressed:
            self.tokens_since_progress = 0
            self.turns_since_progress = 0
            self.image_downgrades_since_progress = 0
            self.high_image_share_streak = 0
            self.budget_changes_since_progress = 0
            self._set_budget(
                self.budget_tokens + self.config.step_tokens,
                "level_progress_keep_context",
                force=True,
            )
            if tps_ratio >= 0.80:
                self._set_image_scale(
                    self.image_scale + self.config.image_step,
                    "level_progress_restore_image",
                )
        else:
            self.tokens_since_progress += delta_tokens
            self.turns_since_progress += 1
        if current_level is not None:
            self.last_level = current_level

        pressure = self.last_used_tokens / max(1, self.budget_tokens)
        trim_rate = self._trim_rate()
        cache_healthy = (
            self.cache_hit_ema is None
            or self.cache_hit_ema >= self.config.cache_hit_healthy
        )
        cache_low = (
            self.cache_hit_ema is not None
            and self.cache_hit_ema < self.config.cache_hit_low
        )
        if not progressed:
            if (
                tps_ratio < self.config.slow_tps_ratio
                and self.budget_tokens > self.config.min_budget_tokens
                and cache_healthy
            ):
                self._set_budget(
                    self.budget_tokens - self.config.step_tokens,
                    "slow_throughput_reduce_context",
                )
                if trim_rate >= self.config.trim_rate_high:
                    self._set_image_scale(
                        self.image_scale - self.config.image_step,
                        "slow_throughput_reduce_image",
                    )
            elif (
                trim_rate >= self.config.trim_rate_high
                and (tps_ratio >= 0.85 or cache_low)
                and self.budget_tokens < self.config.max_budget_tokens
            ):
                self._set_budget(
                    self.budget_tokens + self.config.step_tokens,
                    "trim_churn_expand_context",
                )
            elif (
                self.tokens_since_progress
                >= self.config.progress_token_horizon
                and self.turns_since_progress
                >= self.config.progress_turn_horizon
                and self.budget_tokens > self.config.min_budget_tokens
            ):
                self._set_budget(
                    self.budget_tokens - self.config.step_tokens,
                    "stagnation_speed_context",
                )
            elif (
                pressure > 0.90
                and trim_rate < self.config.trim_rate_high
                and (tps_ratio >= 0.90 or cache_low)
                and self.budget_tokens < self.config.max_budget_tokens
            ):
                self._set_budget(
                    self.budget_tokens + self.config.step_tokens,
                    "healthy_pressure_expand_context",
                )
        return {
            "turn": self.turns,
            "action_num": action_num,
            "level": current_level,
            "level_transition": progressed,
            "generated_tokens": total_tokens,
            "delta_tokens": delta_tokens,
            "elapsed_seconds": round(elapsed, 6),
            "tokens_per_second": round(tps, 3),
            "tps_ratio": round(tps_ratio, 4),
            "budget_tokens": self.budget_tokens,
            "drain_tokens": self.drain_tokens(),
            "image_scale": self.image_scale,
            "trim_events": self.trim_events,
            "trim_attempts": self.trim_attempts,
            "trim_rate": round(trim_rate, 4),
            "cache_hit_ema": (
                round(self.cache_hit_ema, 4)
                if self.cache_hit_ema is not None
                else None
            ),
            "image_share_ema": (
                round(self.image_share_ema, 4)
                if self.image_share_ema is not None
                else None
            ),
            "image_downgrades_since_progress": (
                self.image_downgrades_since_progress
            ),
            "high_image_share_streak": self.high_image_share_streak,
            "tokens_since_progress": self.tokens_since_progress,
            "turns_since_progress": self.turns_since_progress,
            "last_reason": self.last_reason,
            "budget_changes_since_progress": (
                self.budget_changes_since_progress
            ),
        }

    def status(self) -> dict[str, Any]:
        return {
            "config": asdict(self.config),
            "budget_tokens": self.budget_tokens,
            "drain_tokens": self.drain_tokens(),
            "image_scale": self.image_scale,
            "turns": self.turns,
            "trim_events": self.trim_events,
            "trim_attempts": self.trim_attempts,
            "trim_rate": round(self._trim_rate(), 4),
            "ema_tps": self.ema_tps,
            "cache_hit_ema": (
                round(self.cache_hit_ema, 4)
                if self.cache_hit_ema is not None
                else None
            ),
            "image_share_ema": (
                round(self.image_share_ema, 4)
                if self.image_share_ema is not None
                else None
            ),
            "image_downgrades_since_progress": (
                self.image_downgrades_since_progress
            ),
            "high_image_share_streak": self.high_image_share_streak,
            "tokens_since_progress": self.tokens_since_progress,
            "turns_since_progress": self.turns_since_progress,
            "last_reason": self.last_reason,
            "budget_changes_since_progress": (
                self.budget_changes_since_progress
            ),
        }


def _safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._") or "agent"


def _append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(payload, sort_keys=True) + "\n"
        with _TELEMETRY_LOCK:
            with path.open("a", encoding="utf-8") as handle:
                handle.write(line)
    except Exception:
        pass


def _level_from_summary(summary: Any) -> int | None:
    if not isinstance(summary, dict):
        return None
    value = summary.get("level")
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _action_from_summary(summary: Any) -> int | None:
    if not isinstance(summary, dict):
        return None
    value = summary.get("end_action_num")
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def install(
    tool_agent_cls: type,
    vision_module: Any,
    *,
    base_budget_tokens: int,
    telemetry_dir: Path,
    status_path: Path,
    config: AdaptiveContextConfig | None = None,
    tool_agent_module: Any | None = None,
    split_image_tokens: Callable[
        [list[dict[str, Any]]],
        tuple[list[dict[str, Any]], int],
    ]
    | None = None,
) -> dict[str, Any]:
    """Install fail-open adaptive context controls on a ToolAgent class."""

    resolved = config or AdaptiveContextConfig.from_env(
        base_budget_tokens=base_budget_tokens,
    )
    if not resolved.enabled:
        return {
            "installed": False,
            "enabled": False,
            "reason": "disabled_by_config",
            "config": asdict(resolved),
        }
    if getattr(tool_agent_cls, "_arc3_adaptive_context_installed", False):
        return {
            "installed": True,
            "enabled": True,
            "reason": "already_installed",
            "config": asdict(resolved),
        }
    required = (
        "analyze",
        "_ensure_session",
        "_trim_messages_for_context",
        "_note_history_evicted",
        "_estimate_request_input_tokens",
    )
    missing = [
        name
        for name in required
        if not callable(getattr(tool_agent_cls, name, None))
    ]
    if missing:
        return {
            "installed": False,
            "enabled": True,
            "reason": "missing_hooks: " + ", ".join(missing),
            "config": asdict(resolved),
        }

    original_analyze = tool_agent_cls.analyze
    original_ensure_session = tool_agent_cls._ensure_session
    original_trim = tool_agent_cls._trim_messages_for_context
    original_evicted = tool_agent_cls._note_history_evicted
    original_usage = getattr(
        tool_agent_cls,
        "_accumulate_usage_tokens",
        None,
    )
    original_drain_tokens = getattr(
        tool_agent_module,
        "_context_drain_tokens",
        None,
    )
    original_image_scale: Callable[[], int] | None = getattr(
        vision_module,
        "current_grid_image_upscale",
        None,
    )

    def attach_controller(self: Any, force: bool = False) -> AdaptiveContextController:
        existing = getattr(self, "_arc3_adaptive_budget", None)
        if existing is not None and not force:
            return existing
        controller = AdaptiveContextController(resolved)
        self._arc3_adaptive_budget = controller
        self._arc3_adaptive_session = getattr(
            self,
            "_session_runtime_dir",
            None,
        )
        return controller

    def ensure_session(self: Any, state_path: Path):
        previous_runtime = getattr(self, "_session_runtime_dir", None)
        result = original_ensure_session(self, state_path)
        current_runtime = getattr(self, "_session_runtime_dir", None)
        if previous_runtime != current_runtime:
            attach_controller(self, force=True)
        else:
            attach_controller(self)
        return result

    def analyze(self: Any, state_path: Path, *args: Any, **kwargs: Any):
        controller = attach_controller(self)
        token = _ACTIVE_IMAGE_SCALE.set(controller.image_scale)
        drain_token = _ACTIVE_DRAIN_TOKENS.set(controller.drain_tokens())
        started = time.monotonic()
        try:
            return original_analyze(self, state_path, *args, **kwargs)
        finally:
            try:
                elapsed = time.monotonic() - started
                summary = getattr(self, "_last_step_summary", None)
                observation = controller.observe_turn(
                    generated_tokens=getattr(
                        self,
                        "_session_generated_tokens",
                        0,
                    ),
                    elapsed_seconds=elapsed,
                    level=_level_from_summary(summary),
                    level_transition=bool(
                        isinstance(summary, dict)
                        and summary.get("level_transition")
                    ),
                    action_num=_action_from_summary(summary),
                )
                game = _safe_name(str(getattr(self, "_diag_name", "agent")))
                _append_jsonl(
                    telemetry_dir / f"{game}.jsonl",
                    observation,
                )
                _append_jsonl(
                    telemetry_dir / "latest.jsonl",
                    {
                        "game": game,
                        **observation,
                        "status": controller.status(),
                    },
                )
            except Exception:
                pass
            finally:
                _ACTIVE_IMAGE_SCALE.reset(token)
                _ACTIVE_DRAIN_TOKENS.reset(drain_token)

    def trim_messages(
        self: Any,
        messages: list[dict[str, Any]],
        *args: Any,
        **kwargs: Any,
    ):
        controller = attach_controller(self)
        original_budget = self._context_budget_tokens
        original_extra = int(kwargs.get("extra_safety_tokens") or 0)
        try:
            tools = kwargs.get("tools")
            used = self._estimate_request_input_tokens(
                messages,
                tools=tools,
            )
            dynamic_budget, deep_drain = controller.prepare_trim(used)
            image_tokens = 0
            if split_image_tokens is not None:
                try:
                    _, image_tokens = split_image_tokens(messages)
                except Exception:
                    image_tokens = 0
            controller.observe_prompt(
                prompt_tokens=used,
                image_tokens=int(image_tokens or 0),
            )
            self._context_budget_tokens = dynamic_budget
            kwargs["extra_safety_tokens"] = original_extra + deep_drain
        except Exception:
            controller = attach_controller(self)
            dynamic_budget = original_budget
        drain_token = _ACTIVE_DRAIN_TOKENS.set(controller.drain_tokens())
        try:
            return original_trim(self, messages, *args, **kwargs)
        finally:
            _ACTIVE_DRAIN_TOKENS.reset(drain_token)
            self._context_budget_tokens = original_budget

    def note_evicted(self: Any, *args: Any, **kwargs: Any):
        result = original_evicted(self, *args, **kwargs)
        try:
            attach_controller(self).record_trim(did_trim=True)
        except Exception:
            pass
        return result

    def accumulate_usage(
        self: Any,
        usage: dict[str, Any] | None,
        *args: Any,
        **kwargs: Any,
    ):
        result = original_usage(self, usage, *args, **kwargs)
        try:
            if isinstance(usage, dict):
                prompt_tokens = int(
                    usage.get("prompt_tokens")
                    or usage.get("input_tokens")
                    or 0
                )
                details = usage.get("prompt_tokens_details") or {}
                cached_tokens = int(
                    details.get("cached_tokens")
                    or usage.get("cached_tokens")
                    or 0
                )
                attach_controller(self).observe_usage(
                    prompt_tokens=prompt_tokens,
                    cached_tokens=cached_tokens,
                )
        except Exception:
            pass
        return result

    if original_image_scale is not None:
        def current_grid_image_upscale() -> int:
            override = _ACTIVE_IMAGE_SCALE.get()
            if override is not None:
                return max(1, int(override))
            return max(1, int(original_image_scale()))

        vision_module.current_grid_image_upscale = current_grid_image_upscale

    if original_drain_tokens is not None:
        def dynamic_context_drain_tokens() -> int:
            override = _ACTIVE_DRAIN_TOKENS.get()
            if override is not None:
                return max(0, int(override))
            return max(0, int(original_drain_tokens()))

        tool_agent_module._context_drain_tokens = dynamic_context_drain_tokens

    tool_agent_cls.analyze = analyze
    tool_agent_cls._ensure_session = ensure_session
    tool_agent_cls._trim_messages_for_context = trim_messages
    tool_agent_cls._note_history_evicted = note_evicted
    if callable(original_usage):
        tool_agent_cls._accumulate_usage_tokens = accumulate_usage
    tool_agent_cls._arc3_adaptive_context_installed = True
    tool_agent_cls._arc3_adaptive_context_config = resolved
    status = {
        "installed": True,
        "enabled": True,
        "reason": "patched",
        "config": asdict(resolved),
        "telemetry_dir": str(telemetry_dir),
        "vision_scale_patched": original_image_scale is not None,
        "dynamic_drain_patched": original_drain_tokens is not None,
    }
    try:
        status_path.parent.mkdir(parents=True, exist_ok=True)
        status_path.write_text(
            json.dumps(status, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except Exception:
        pass
    return status
