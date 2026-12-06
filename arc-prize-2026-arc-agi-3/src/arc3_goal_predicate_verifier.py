"""Observed-history verifier for model-authored ARC3 goal predicates."""

from __future__ import annotations

import json
import os
import textwrap
from pathlib import Path
from typing import Any


PROMPT = """=== OBSERVED GOAL PREDICATE VERIFIER ===
When goal identity is uncertain, write a small deterministic predicate
`goal_fn(frame, history) -> bool` using only visible frames and observable
action/effect history. For planning, call `validate_goal_predicate(goal_fn)`
without a level; this validates cross-level transfer against prior completions.
Use `level=...` only for retrospective single-level diagnosis.
The predicate must be true before every observed level completion and false on
observed non-boundary transitions. Planning requires at least two observed
boundaries and ten observed negatives by default; one-boundary or low-negative
agreement is weak transfer evidence. Both minima are hard-clamped and cannot be
lowered by an argument.
Do not spend a planning-validation call until the visible history contains
these minima.
Repair the earliest counterexample before using the predicate. Passing observed
history is evidence, not a hidden-rule proof. If planning is blocked, address
every reported `blocking_reasons` item before retrying.
=== END OBSERVED GOAL PREDICATE VERIFIER ===
"""


HELPER_SOURCE = r'''
def validate_goal_predicate(
    goal_fn,
    level=None,
    history_window=3,
    mismatch_limit=20,
    min_boundaries=2,
    min_negatives=10,
):
    def evaluate(grid_value, history_value):
        # A predicate is evidence, not a controller. Temporarily replace the
        # snippet's action entry point so a predicate cannot spend a real
        # environment action while being validated.
        missing = object()
        previous_action = runtime_globals.get("action", missing)

        def forbidden_action(*_args, **_kwargs):
            raise RuntimeError(
                "goal_fn must not execute environment actions"
            )

        runtime_globals["action"] = forbidden_action
        try:
            return goal_fn(grid_value, history_value)
        finally:
            if previous_action is missing:
                runtime_globals.pop("action", None)
            else:
                runtime_globals["action"] = previous_action

    if not callable(goal_fn):
        raise TypeError("goal_fn must be callable")
    history_window = max(1, min(32, int(history_window)))
    mismatch_limit = max(1, min(100, int(mismatch_limit)))
    min_boundaries = max(2, min(32, int(min_boundaries)))
    min_negatives = max(10, min(256, int(min_negatives)))
    target_level = None if level is None else int(level)
    scope = (
        "game_history_cross_level"
        if target_level is None
        else "single_level_diagnostic"
    )
    entries = _episodic_entries()
    history = []
    history_level = None
    observations = []
    false_positives = []
    false_negatives = []
    errors = []
    for index in range(1, len(entries) + 1):
        before, _after, actual = _epistemic_transition(index)
        action_name = _epistemic_action(actual.get("action"))
        effect_name = str(actual.get("effect") or "")
        actual_level = int(actual.get("level_before") or 1)
        if history_level is None:
            history_level = actual_level
        elif actual_level != history_level:
            history.clear()
            history_level = actual_level
        if before:
            if target_level is None or actual_level == target_level:
                completed = bool(
                    actual.get("level_completed")
                    or int(actual.get("level_after") or actual_level)
                    > actual_level
                )
                snapshot = [
                    {
                        "action": item["action"],
                        "effect": item["effect"],
                    }
                    for item in history[-history_window:]
                ]
                try:
                    predicted = evaluate(
                        [list(row) for row in before],
                        snapshot,
                    )
                    if type(predicted) is not bool:
                        raise TypeError(
                            "goal_fn must return bool"
                        )
                except Exception as exc:
                    if len(errors) < mismatch_limit:
                        errors.append(
                            {
                                "transition_index": index,
                                "evidence_id": actual.get("evidence_id"),
                                "kind": "error",
                                "error": repr(exc),
                            }
                        )
                    predicted = None
                if predicted is not None:
                    observation = {
                        "transition_index": index,
                        "evidence_id": actual.get("evidence_id"),
                        "level": actual_level,
                        "completed": completed,
                        "predicted": predicted,
                        "action": action_name,
                        "effect": effect_name,
                    }
                    observations.append(observation)
                    if completed and not predicted:
                        observation["kind"] = "false_negative"
                        if len(false_negatives) < mismatch_limit:
                            false_negatives.append(observation)
                    elif not completed and predicted:
                        observation["kind"] = "false_positive"
                        if len(false_positives) < mismatch_limit:
                            false_positives.append(observation)
        history.append(
            {"action": action_name, "effect": effect_name}
        )
    boundary_count = sum(
        item["completed"] for item in observations
    )
    negative_count = sum(
        not item["completed"] for item in observations
    )
    current, current_frame = _episodic_grid_at()
    current_level = int(getattr(current_frame, "level", 1))
    current_scope_matches = (
        target_level is None or target_level == current_level
    )
    current_history = []
    for index in range(len(entries), 0, -1):
        item = _episodic_effect(index)
        if int(item.get("level_before") or 1) != current_level:
            break
        current_history.append(
            {
                "action": _epistemic_action(item.get("action")),
                "effect": str(item.get("effect") or ""),
            }
        )
        if len(current_history) >= history_window:
            break
    current_history.reverse()
    current_error = None
    try:
        current_satisfied = evaluate(
            [list(row) for row in current],
            current_history,
        )
        if type(current_satisfied) is not bool:
            raise TypeError("goal_fn must return bool")
    except Exception as exc:
        current_satisfied = None
        current_error = repr(exc)
    mismatches = sorted(
        [
            *false_negatives,
            *false_positives,
        ],
        key=lambda item: item["transition_index"],
    )
    failures = sorted(
        [*mismatches, *errors],
        key=lambda item: item["transition_index"],
    )
    first_counterexample = failures[0] if failures else None
    blocking_reasons = []
    if mismatches:
        blocking_reasons.append("observed_history_mismatch")
    if errors:
        blocking_reasons.append("predicate_errors")
    if boundary_count < min_boundaries:
        blocking_reasons.append("insufficient_boundary_support")
    if negative_count < min_negatives:
        blocking_reasons.append("insufficient_negative_support")
    if current_error is not None:
        blocking_reasons.append("current_frame_error")
    if not current_scope_matches:
        blocking_reasons.append("stale_level_scope")
    if target_level is not None:
        blocking_reasons.append("single_level_diagnostic_only")
    observed_history_consistent = bool(
        not mismatches
        and not errors
        and current_error is None
    )
    return {
        "enabled": True,
        "level": target_level,
        "scope": scope,
        "minimum_boundaries": min_boundaries,
        "minimum_negatives": min_negatives,
        "observations": len(observations),
        "boundary_observations": boundary_count,
        "negative_observations": negative_count,
        "observed_history_consistent": observed_history_consistent,
        "false_negatives": false_negatives,
        "false_positives": false_positives,
        "first_counterexample": first_counterexample,
        "errors": errors,
        "blocking_reasons": blocking_reasons,
        "current_level": current_level,
        "current_scope_matches": current_scope_matches,
        "current_satisfied": current_satisfied,
        "current_error": current_error,
        "ready_for_goal_planning": not blocking_reasons,
        "claim_boundary": (
            "Observed-history validation only. A passing predicate is a "
            "falsifiable working hypothesis, not a hidden-rule proof."
        ),
    }
'''


def patch_sandbox_source(source: str) -> str:
    marker = '    runtime_globals["validate_world_model"] = validate_world_model'
    if "def validate_goal_predicate(" in source:
        return source
    if source.count(marker) != 1:
        raise RuntimeError(
            "world-model runtime marker must occur exactly once"
        )
    helper = textwrap.indent(
        textwrap.dedent(HELPER_SOURCE).strip("\n"),
        "    ",
    )
    replacement = (
        helper
        + "\n\n"
        + marker
        + '\n    runtime_globals["validate_goal_predicate"] = '
        "validate_goal_predicate"
    )
    return source.replace(marker, replacement, 1)


def _install_prompt(tool_agent_cls: type) -> None:
    if getattr(tool_agent_cls, "_arc3_goal_verifier_prompt", False):
        return
    original_prompt = tool_agent_cls._build_user_prompt
    original_analyze = tool_agent_cls.analyze

    def build_user_prompt(self: Any, *args: Any, **kwargs: Any) -> str:
        value = original_prompt(self, *args, **kwargs)
        current = getattr(self, "_system_prompt", None)
        if isinstance(current, str) and PROMPT in current:
            return value
        return value if PROMPT in value else value + "\n\n" + PROMPT

    def analyze(self: Any, *args: Any, **kwargs: Any):
        current = getattr(self, "_system_prompt", None)
        if isinstance(current, str) and PROMPT not in current:
            self._system_prompt = current.rstrip("\n") + "\n\n" + PROMPT
        return original_analyze(self, *args, **kwargs)

    tool_agent_cls._build_user_prompt = build_user_prompt
    tool_agent_cls.analyze = analyze
    tool_agent_cls._arc3_goal_verifier_prompt = True


def _enabled(value: Any) -> bool:
    if value is None:
        value = os.environ.get("ARC3_GOAL_PREDICATE_VERIFIER", "1")
    return str(value).strip().lower() not in {
        "0",
        "false",
        "off",
        "no",
    }


def install(
    tool_agent_cls: type,
    sandbox_module: Any,
    *,
    strict: bool = False,
    status_path: Path | None = None,
    enabled: Any = None,
) -> dict[str, Any]:
    try:
        enabled_value = _enabled(enabled)
        if enabled_value:
            sandbox_module._SANDBOX_BOOTSTRAP = patch_sandbox_source(
                sandbox_module._SANDBOX_BOOTSTRAP
            )
            _install_prompt(tool_agent_cls)
            result = {
                "installed": True,
                "enabled": True,
                "tool": "validate_goal_predicate",
                "status_path": (
                    str(status_path) if status_path is not None else None
                ),
                "claim_boundary": (
                    "Observed-history goal predicate verification only; no "
                    "action, reset, hidden-rule access, or autonomous planning."
                ),
            }
        else:
            result = {
                "installed": False,
                "enabled": False,
                "reason": "disabled_by_config",
                "status_path": (
                    str(status_path) if status_path is not None else None
                ),
            }
    except Exception as exc:
        result = {
            "installed": False,
            "enabled": True,
            "reason": repr(exc),
        }
        if strict:
            raise
    if status_path is not None:
        Path(status_path).parent.mkdir(parents=True, exist_ok=True)
        Path(status_path).write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return result
