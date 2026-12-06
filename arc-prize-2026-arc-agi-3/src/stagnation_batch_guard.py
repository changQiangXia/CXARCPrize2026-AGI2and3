"""Conservative single-step recovery after sustained no-level progress."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StagnationDecision:
    severity: str
    priority_multiplier: float
    stop_after_first: bool
    reason: str


@dataclass(frozen=True)
class RegroundDecision:
    should_request: bool
    severity: str
    reports: int
    reason: str


class StagnationBatchGuard:
    """Cap an in-flight batch after sustained lack of level progress.

    The guard never invents an action and never blocks the first action in a
    batch. It allows that action to execute, then forces an observation before
    more actions can run.
    """

    def __init__(
        self,
        *,
        soft_actions: int = 120,
        hard_actions: int = 180,
        soft_tokens: int = 80_000,
        hard_tokens: int = 160_000,
        min_level: int = 2,
    ) -> None:
        if min(soft_actions, hard_actions, soft_tokens, hard_tokens) < 1:
            raise ValueError("stagnation thresholds must be positive")
        if hard_actions < soft_actions or hard_tokens < soft_tokens:
            raise ValueError("hard thresholds must be >= soft thresholds")
        self.soft_actions = int(soft_actions)
        self.hard_actions = int(hard_actions)
        self.soft_tokens = int(soft_tokens)
        self.hard_tokens = int(hard_tokens)
        self.min_level = max(1, int(min_level))

    def classify(
        self,
        *,
        level: int,
        actions_since_progress: int,
        tokens_since_progress: int,
    ) -> tuple[str, float]:
        if level < self.min_level:
            return "none", 1.0
        actions = max(0, int(actions_since_progress))
        tokens = max(0, int(tokens_since_progress))
        if actions >= self.hard_actions or tokens >= self.hard_tokens:
            return "hard", 0.4
        if actions >= self.soft_actions or tokens >= self.soft_tokens:
            return "soft", 0.65
        return "none", 1.0

    def decide(
        self,
        *,
        level: int,
        actions_since_progress: int,
        tokens_since_progress: int,
        actions_executed_in_call: int,
    ) -> StagnationDecision:
        severity, multiplier = self.classify(
            level=level,
            actions_since_progress=actions_since_progress,
            tokens_since_progress=tokens_since_progress,
        )
        stop = severity != "none" and actions_executed_in_call >= 1
        reason = (
            f"{severity}_stagnation"
            if severity != "none"
            else "below_threshold"
        )
        return StagnationDecision(
            severity=severity,
            priority_multiplier=multiplier,
            stop_after_first=stop,
            reason=reason,
        )


class StagnationRegroundGuard:
    """Request a small number of no-action re-grounding turns."""

    def __init__(
        self,
        *,
        soft_actions: int = 120,
        hard_actions: int = 180,
        soft_tokens: int = 80_000,
        hard_tokens: int = 160_000,
        min_level: int = 2,
        cooldown_actions: int = 60,
        cooldown_tokens: int = 40_000,
        max_reports: int = 2,
    ) -> None:
        if min(
            soft_actions,
            hard_actions,
            soft_tokens,
            hard_tokens,
            cooldown_actions,
            cooldown_tokens,
            max_reports,
        ) < 1:
            raise ValueError("reground thresholds must be positive")
        if hard_actions < soft_actions or hard_tokens < soft_tokens:
            raise ValueError("hard thresholds must be >= soft thresholds")
        self.soft_actions = int(soft_actions)
        self.hard_actions = int(hard_actions)
        self.soft_tokens = int(soft_tokens)
        self.hard_tokens = int(hard_tokens)
        self.min_level = max(1, int(min_level))
        self.cooldown_actions = int(cooldown_actions)
        self.cooldown_tokens = int(cooldown_tokens)
        self.max_reports = int(max_reports)
        self.level: int | None = None
        self.reports = 0
        self.last_action_mark = 0
        self.last_token_mark = 0

    def _reset_level(self, level: int) -> None:
        if level != self.level:
            self.level = level
            self.reports = 0
            self.last_action_mark = 0
            self.last_token_mark = 0

    def decide(
        self,
        *,
        level: int,
        actions_since_progress: int,
        tokens_since_progress: int,
    ) -> RegroundDecision:
        level = max(1, int(level))
        actions = max(0, int(actions_since_progress))
        tokens = max(0, int(tokens_since_progress))
        if level < self.min_level:
            return RegroundDecision(False, "none", 0, "below_min_level")
        self._reset_level(level)
        if self.reports >= self.max_reports:
            return RegroundDecision(False, "none", self.reports, "reports_exhausted")
        hard = actions >= self.hard_actions or tokens >= self.hard_tokens
        soft = actions >= self.soft_actions or tokens >= self.soft_tokens
        if not soft:
            return RegroundDecision(False, "none", self.reports, "below_threshold")
        cooled = (
            self.reports == 0
            or actions - self.last_action_mark >= self.cooldown_actions
            or tokens - self.last_token_mark >= self.cooldown_tokens
        )
        if not cooled:
            return RegroundDecision(False, "none", self.reports, "cooldown")
        self.reports += 1
        self.last_action_mark = actions
        self.last_token_mark = tokens
        severity = "hard" if hard else "soft"
        return RegroundDecision(
            True,
            severity,
            self.reports,
            f"{severity}_stagnation",
        )
