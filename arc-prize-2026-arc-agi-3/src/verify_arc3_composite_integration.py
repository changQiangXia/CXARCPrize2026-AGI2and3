"""Verify the deterministic ARC3 composite hooks can coexist at runtime."""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "research" / "work" / "dprime-base" / "ARC3-Inference"
for path in (ROOT, VENDOR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from src.arc3_episodic_controller import (
    EpisodicConfig,
    install as install_episodic,
)
from src.arc3_composite_circuit_breaker import (
    capture_methods as capture_circuit_methods,
    install as install_circuit_breaker,
)
from src.arc3_epistemic_controller import (
    EpistemicConfig,
    install as install_epistemic,
)
from src.arc3_goal_predicate_verifier import install as install_goal_verifier
from src.arc3_runtime_postprocess import (
    RuntimeConfig,
    install as install_runtime,
)
from src.build_arc3_top3_action_prior_candidate import patched_memory_source
from src.verify_arc3_epistemic_integration import _frame


class CompositeToolAgent:
    _system_prompt = "BASE SYSTEM PROMPT"

    def __init__(self) -> None:
        self._history_messages: list[dict[str, Any]] = []
        self._last_step_summary: dict[str, Any] = {"level": 1}
        self._current_valid_actions: list[str] = []

    def analyze(self, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        return {"ok": True}

    def _build_user_prompt(self, *_args: Any, **_kwargs: Any) -> str:
        return "BASE USER PROMPT"

    def _ensure_session(self, *_args: Any, **_kwargs: Any) -> None:
        return None

    def _note_history_evicted(self) -> None:
        return None

    def _trim_messages_for_context(
        self,
        messages: list[dict[str, Any]],
        *_args: Any,
        **_kwargs: Any,
    ) -> list[dict[str, Any]]:
        return messages

    def _normalize_python_actions(self, value: Any) -> Any:
        return value

    def _compact_action_result(self, value: Any) -> Any:
        return value

    def _action_guard_hook(
        self,
        *_args: Any,
        **_kwargs: Any,
    ) -> None:
        return None


def verify(
    output: Path | None = None,
) -> dict[str, Any]:
    from inference.agent import python_tool_sandbox

    original_bootstrap = python_tool_sandbox._SANDBOX_BOOTSTRAP
    checks: dict[str, bool] = {}
    statuses: dict[str, Any] = {}
    try:
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            memory_namespace: dict[str, Any] = {}
            exec(
                compile(
                    patched_memory_source(),
                    "<composite-patched-memory>",
                    "exec",
                ),
                memory_namespace,
            )
            memory_status = memory_namespace["install_solved_level_memory"](
                CompositeToolAgent,
                lambda _path: (None, []),
                config=memory_namespace["MemoryConfig"](
                    enabled=True,
                    action_prior=True,
                    action_prior_limit=3,
                    action_prior_min_actions=30,
                ),
                strict=True,
            )
            circuit_base_methods = capture_circuit_methods(
                CompositeToolAgent
            )
            runtime_status = install_runtime(
                CompositeToolAgent,
                config=RuntimeConfig(
                    phase_failure_guard=True,
                    phase_failure_hints=False,
                    phase_failure_history=3,
                    phase_failure_max_keys=128,
                    phase_failure_key_mode="context",
                ),
                strict=True,
                status_path=temp / "runtime_status.json",
            )
            episodic_status = install_episodic(
                CompositeToolAgent,
                lambda _path: (None, []),
                config=EpisodicConfig(
                    store_root=str(temp / "episodic"),
                    metrics_root=str(temp / "metrics"),
                ),
                strict=True,
            )
            epistemic_status = install_epistemic(
                CompositeToolAgent,
                config=EpistemicConfig(
                    effect_model=False,
                    click_model=False,
                ),
                strict=True,
                status_path=temp / "epistemic_status.json",
            )
            goal_status = install_goal_verifier(
                CompositeToolAgent,
                python_tool_sandbox,
                strict=True,
                enabled=True,
                status_path=temp / "goal_status.json",
            )
            circuit_status = install_circuit_breaker(
                CompositeToolAgent,
                circuit_base_methods,
                status_path=temp / "circuit_breaker_status.json",
            )
            statuses = {
                "memory": memory_status,
                "runtime": runtime_status,
                "episodic": episodic_status,
                "epistemic": epistemic_status,
                "goal": goal_status,
                "circuit_breaker": circuit_status,
            }
            checks["memory_installed"] = bool(
                memory_status.get("installed")
            )
            checks["runtime_installed"] = bool(
                runtime_status.get("installed")
            )
            checks["episodic_installed"] = bool(
                episodic_status.get("installed")
            )
            checks["epistemic_installed"] = bool(
                epistemic_status.get("installed")
            )
            checks["goal_installed"] = bool(goal_status.get("installed"))
            checks["circuit_breaker_installed"] = bool(
                circuit_status.get("installed")
            )
            checks["circuit_breaker_not_triggered"] = (
                circuit_status.get("triggered") is False
                and int(circuit_status.get("fallback_count") or 0) == 0
            )
            checks["circuit_breaker_guards_optional_hooks"] = (
                "_normalize_python_actions"
                in (circuit_status.get("guarded_methods") or [])
                and "_trim_messages_for_context"
                in (circuit_status.get("guarded_methods") or [])
            )
            checks["learned_priors_disabled"] = not (
                {
                    "counterfactual_effect_scores",
                    "counterfactual_click_scores",
                }
                & set(epistemic_status.get("tools") or [])
            )

            agent = CompositeToolAgent()
            agent._slm_levels = [
                {
                    "level": 1,
                    "n_actions": 30,
                    "actions": (
                        ["RIGHT"] * 12
                        + ["DOWN"] * 10
                        + ["INTERACT"] * 8
                    ),
                    "reasoning": "verified control sequence",
                    "rule": "move to the target and interact",
                    "asked": True,
                    "asks_left": 0,
                }
            ]
            agent._slm_block_text = ""
            agent._note_history_evicted()
            system_prompt = str(agent._system_prompt)
            user_prompt = agent._build_user_prompt()
            checks["top3_prior_in_system_prompt"] = (
                "Next-level control candidate prior (evidence, not command): "
                "RIGHT, DOWN, INTERACT"
                in system_prompt
            )
            checks["epistemic_prompt_preserved"] = (
                "GOAL-FIRST EPISTEMIC TOOLKIT" in system_prompt
                or "GOAL-FIRST EPISTEMIC TOOLKIT" in user_prompt
            )
            checks["goal_prompt_preserved"] = (
                "OBSERVED GOAL PREDICATE VERIFIER" in user_prompt
            )
            state_path = temp / "tool_runtime_state.json"
            state_path.write_text("{}\n", encoding="utf-8")
            checks["analysis_preserved"] = (
                agent.analyze(state_path) == {"ok": True}
            )
            runtime_controller = agent._runtime_postprocess
            checks["phase_guard_config_resolved"] = (
                runtime_controller.config.phase_failure_guard is True
                and runtime_controller.config.phase_failure_hints is False
                and runtime_controller.config.phase_failure_history == 3
                and runtime_controller.config.phase_failure_key_mode
                == "context"
            )
            checks["authoritative_guard_hook_preserved"] = callable(
                agent._action_guard_hook
            )

            before = [[0 for _ in range(9)] for _ in range(9)]
            before[4][2] = 1
            after = [row[:] for row in before]
            after[4][2] = 0
            after[4][3] = 1
            initial = {
                "current_frame": _frame(after, 2),
                "history": [
                    {
                        "action": "RESET",
                        "frame": _frame(before, 0),
                        "result": {},
                        "last_action_result": {},
                    },
                    {
                        "action": "RIGHT",
                        "frame": _frame(after, 1),
                        "result": {"gameplay_changed": True},
                        "last_action_result": {},
                    },
                ],
                "valid_actions": [
                    "ACTION1",
                    "ACTION2",
                    "ACTION3",
                    "ACTION4",
                    "ACTION5",
                    "ACTION6",
                ],
                "last_action_result": {},
            }
            result = python_tool_sandbox.run_sandboxed_python(
                code=(
                    "roles = object_roles()\n"
                    "goals = goal_hypotheses()\n"
                    "candidates = candidate_actions(limit=5)\n"
                    "supervisor = supervisor_status()\n"
                    "def observed_goal(grid, history):\n"
                    "    return grid[4][3] == 1\n"
                    "predicate = validate_goal_predicate(observed_goal)\n"
                    "result = [roles, goals, candidates, supervisor, predicate]\n"
                ),
                timeout_seconds=15,
                initial_state=initial,
                action_handler=lambda *_args, **_kwargs: {},
            )
            checks["sandbox_execution_ok"] = result.get("error") == ""
            roles, goals, candidates, supervisor, predicate = (
                result.get("result") or [{}, {}, {}, {}, {}]
            )
            checks["combined_bootstrap_exports_roles"] = (
                (roles.get("roles") or [{}])[0].get("role")
                == "controlled_entity_candidate"
            )
            checks["combined_bootstrap_exports_goals"] = bool(
                goals.get("hypotheses")
            )
            checks["combined_bootstrap_exports_candidates"] = bool(
                candidates.get("candidates")
            )
            checks["combined_bootstrap_exports_supervisor"] = (
                "do not reset"
                in str(supervisor.get("claim_boundary", "")).lower()
            )
            checks["goal_predicate_evaluated_without_support_error"] = (
                predicate.get("observed_history_consistent") is True
                and predicate.get("ready_for_goal_planning") is False
                and not predicate.get("errors")
            )
            checks["no_action_executed"] = (
                result.get("action_results", []) == []
            )
            checks["status_artifacts_written"] = all(
                path.exists()
                for path in (
                    temp / "runtime_status.json",
                    temp / "epistemic_status.json",
                    temp / "goal_status.json",
                    temp / "circuit_breaker_status.json",
                )
            )
    finally:
        python_tool_sandbox._SANDBOX_BOOTSTRAP = original_bootstrap

    failed = [name for name, ok in checks.items() if not ok]
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "statuses": statuses,
        "claim_boundary": (
            "Mocked runtime hook coexistence only. No complete game, hidden "
            "score, kernel push, or submission is claimed."
        ),
    }
    destination = (
        output
        or ROOT / "research" / "ARC3_COMPOSITE_INTEGRATION.json"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    report = verify()
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
