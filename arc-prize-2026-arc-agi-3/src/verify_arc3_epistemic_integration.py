"""Integration checks for the ARC3 goal-first epistemic controller."""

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
from src.arc3_epistemic_controller import (
    EpistemicConfig,
    install as install_epistemic,
    render_prompt,
)


def _frame(grid: list[list[int]], step: int) -> dict[str, Any]:
    return {
        "ascii": "\n".join(
            "".join(str(value) for value in row) for row in grid
        ),
        "step": step,
        "level": 1,
        "shape": [len(grid), len(grid[0])],
        "grid": grid,
    }


class DummyToolAgent:
    _system_prompt = "BASE SYSTEM PROMPT"

    def analyze(self, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        return {"ok": True}

    def _build_user_prompt(self, *_args: Any, **_kwargs: Any) -> str:
        return "BASE USER PROMPT"

    def _ensure_session(self, *_args: Any, **_kwargs: Any) -> None:
        return None


def main() -> None:
    from inference.agent import python_tool_sandbox

    original_bootstrap = python_tool_sandbox._SANDBOX_BOOTSTRAP
    checks: dict[str, bool] = {}
    try:
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            episodic_status = install_episodic(
                DummyToolAgent,
                lambda _path: (None, []),
                config=EpisodicConfig(
                    store_root=str(temp / "episodic"),
                    metrics_root=str(temp / "metrics"),
                ),
                strict=True,
            )
            epistemic_status = install_epistemic(
                DummyToolAgent,
                config=EpistemicConfig(),
                strict=True,
                status_path=temp / "epistemic_install.json",
            )
            checks["episodic_installed"] = bool(episodic_status.get("installed"))
            checks["epistemic_installed"] = bool(epistemic_status.get("installed"))
            checks["all_epistemic_tools_installed"] = all(
                tool in epistemic_status.get("tools", [])
                for tool in (
                    "object_roles",
                    "goal_hypotheses",
                    "hierarchical_lookup",
                    "route_table",
                    "retrieve_similar_objects",
                    "forecast_effect",
                    "candidate_actions",
                    "supervisor_status",
                    "validate_world_model",
                    "counterfactual_effect_scores",
                    "counterfactual_click_scores",
                )
            )
            agent = DummyToolAgent()
            state_path = temp / "state.json"
            state_path.write_text("{}\n", encoding="utf-8")
            analysis = agent.analyze(state_path)
            prompt = agent._build_user_prompt()
            epistemic_prompt = render_prompt(EpistemicConfig())
            combined_prompt = (
                str(getattr(agent, "_system_prompt", ""))
                + "\n\n"
                + prompt
            )
            checks["analysis_preserved"] = analysis == {"ok": True}
            checks["epistemic_prompt_injected"] = (
                epistemic_prompt in combined_prompt
            )
            checks["episodic_prompt_preserved"] = (
                "EVIDENCE-LINKED PLAYBOOK" in combined_prompt
            )
            checks["status_artifact_written"] = (
                temp / "epistemic_install.json"
            ).exists()

            before = [[0 for _ in range(9)] for _ in range(9)]
            before[4][2] = 1
            before[2][6] = 2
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
                    "effects = counterfactual_effect_scores(limit=5)\n"
                    "clicks = counterfactual_click_scores(limit=5)\n"
                    "result = [roles, goals, candidates, supervisor, effects, clicks]\n"
                ),
                timeout_seconds=10,
                initial_state=initial,
                action_handler=lambda *_args, **_kwargs: {},
            )
            checks["sandbox_execution_ok"] = result.get("error") == ""
            roles, goals, candidates, supervisor, effects, clicks = result.get("result") or [
                {},
                {},
                {},
                {},
                {},
                {},
            ]
            checks["controlled_role_detected"] = (
                (roles.get("roles") or [{}])[0].get("role")
                == "controlled_entity_candidate"
            )
            checks["goal_hypothesis_evidence_linked"] = (
                (goals.get("hypotheses") or [{}])[0].get("evidence")
                == ["T000002"]
            )
            checks["candidate_generation_advisory"] = (
                "advisory" in str(candidates.get("claim_boundary", "")).lower()
            )
            checks["supervisor_advisory"] = (
                "do not reset" in str(supervisor.get("claim_boundary", "")).lower()
            )
            checks["effect_model_advisory"] = (
                "does not rank goal progress"
                in str(effects.get("claim_boundary", "")).lower()
            )
            checks["click_model_advisory"] = (
                "autonomous click policy"
                in str(clicks.get("claim_boundary", "")).lower()
            )
            checks["no_action_executed"] = (
                result.get("action_results", []) == []
            )
    finally:
        python_tool_sandbox._SANDBOX_BOOTSTRAP = original_bootstrap

    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
        "failed": [name for name, ok in checks.items() if not ok],
        "ok": all(checks.values()),
    }
    output = ROOT / "research" / "ARC3_EPISTEMIC_INTEGRATION.json"
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
