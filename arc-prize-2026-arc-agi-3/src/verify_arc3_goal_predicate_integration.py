"""Verify observed-goal predicate installation inside the lean sandbox."""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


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
)
from src.arc3_goal_predicate_verifier import install as install_goal_verifier
from src.verify_arc3_epistemic_integration import DummyToolAgent, _frame


def _level_frame(grid, step: int, level: int):
    payload = _frame(grid, step)
    payload["level"] = level
    return payload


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
                config=EpistemicConfig(
                    effect_model=False,
                    click_model=False,
                ),
                strict=True,
                status_path=temp / "epistemic_install.json",
            )
            goal_status = install_goal_verifier(
                DummyToolAgent,
                python_tool_sandbox,
                strict=True,
                enabled=True,
                status_path=temp / "goal_verifier.json",
            )
            checks["episodic_installed"] = bool(
                episodic_status.get("installed")
            )
            checks["epistemic_installed"] = bool(
                epistemic_status.get("installed")
            )
            checks["goal_verifier_installed"] = bool(
                goal_status.get("installed")
            )
            checks["bootstrap_exceeds_argv_ceiling"] = (
                len(python_tool_sandbox._SANDBOX_BOOTSTRAP.encode("utf-8"))
                > 128 * 1024
            )
            agent = DummyToolAgent()
            checks["user_prompt_contains_goal_contract"] = (
                "OBSERVED GOAL PREDICATE VERIFIER"
                in agent._build_user_prompt()
            )
            checks["analysis_preserved"] = agent.analyze() == {"ok": True}

            initial = [[0] * 9 for _ in range(9)]
            near_goal = [row[:] for row in initial]
            near_goal[2][2] = 6
            goal = [row[:] for row in near_goal]
            goal[1][1] = 7
            after_goal = [row[:] for row in goal]
            after_goal[1][1] = 8
            goal_two = [row[:] for row in after_goal]
            goal_two[1][1] = 7
            goal_two[4][4] = 3
            after_goal_two = [row[:] for row in goal_two]
            after_goal_two[1][1] = 8
            later = [row[:] for row in after_goal_two]
            later[3][3] = 4
            final = [row[:] for row in later]
            final[5][5] = 5
            level_one_fillers = []
            for index in range(4):
                grid = [row[:] for row in initial]
                grid[6][index] = 6
                level_one_fillers.append(
                    {
                        "action": "RIGHT",
                        "frame": _level_frame(grid, index + 1, 1),
                        "result": {"gameplay_changed": True},
                        "last_action_result": {},
                    }
                )
            level_two_fillers = []
            for index in range(2):
                grid = [row[:] for row in after_goal]
                grid[6][index] = 5
                level_two_fillers.append(
                    {
                        "action": "RIGHT",
                        "frame": _level_frame(grid, index + 10, 2),
                        "result": {"gameplay_changed": True},
                        "last_action_result": {},
                    }
                )
            history_entries = [
                {
                    "action": "RESET",
                    "frame": _level_frame(initial, 0, 1),
                    "result": {},
                    "last_action_result": {},
                },
                *level_one_fillers,
                {
                    "action": "RIGHT",
                    "frame": _level_frame(near_goal, 5, 1),
                    "result": {"gameplay_changed": True},
                    "last_action_result": {},
                },
                {
                    "action": "DOWN",
                    "frame": _level_frame(goal, 6, 1),
                    "result": {"gameplay_changed": True},
                    "last_action_result": {},
                },
                {
                    "action": "INTERACT",
                    "frame": _level_frame(after_goal, 7, 2),
                    "result": {"level_completed": True},
                    "last_action_result": {},
                },
                *level_two_fillers,
                {
                    "action": "RIGHT",
                    "frame": _level_frame(goal_two, 12, 2),
                    "result": {"gameplay_changed": True},
                    "last_action_result": {},
                },
                {
                    "action": "DOWN",
                    "frame": _level_frame(after_goal_two, 13, 3),
                    "result": {"level_completed": True},
                    "last_action_result": {},
                },
                {
                    "action": "RIGHT",
                    "frame": _level_frame(later, 14, 3),
                    "result": {"gameplay_changed": True},
                    "last_action_result": {},
                },
                {
                    "action": "DOWN",
                    "frame": _level_frame(final, 15, 3),
                    "result": {"gameplay_changed": True},
                    "last_action_result": {},
                },
            ]
            state = {
                "current_frame": _level_frame(final, 15, 3),
                "history": history_entries,
                "valid_actions": [
                    "ACTION1",
                    "ACTION2",
                    "ACTION3",
                    "ACTION4",
                ],
                "last_action_result": {},
            }
            result = python_tool_sandbox.run_sandboxed_python(
                code=(
                    "def exact_goal(grid, history):\n"
                    "    return grid[1][1] == 7\n"
                    "report = validate_goal_predicate(exact_goal)\n"
                    "def blocked_goal(grid, history):\n"
                    "    action(['ACTION1'])\n"
                    "    return False\n"
                    "blocked = validate_goal_predicate(\n"
                    "    blocked_goal, mismatch_limit=2\n"
                    ")\n"
                    "def level_scoped(grid, history):\n"
                    "    if any(\n"
                    "        item['action'] in {'RESET', 'INTERACT'}\n"
                    "        for item in history\n"
                    "    ):\n"
                    "        raise ValueError('cross-level history leaked')\n"
                    "    return grid[1][1] == 7\n"
                    "scoped = validate_goal_predicate(\n"
                    "    level_scoped, level=2\n"
                    ")\n"
                    "stale = validate_goal_predicate(\n"
                    "    exact_goal, level=2, min_boundaries=1\n"
                    ")\n"
                    "result = [report, blocked, scoped, stale]\n"
                ),
                timeout_seconds=10,
                initial_state=state,
                action_handler=lambda *_args, **_kwargs: {},
            )
            checks["sandbox_execution_ok"] = result.get("error") == ""
            report, blocked, scoped, stale = (
                result.get("result") or [{}, {}, {}, {}]
            )
            checks["predicate_ready_after_exact_replay"] = bool(
                report.get("ready_for_goal_planning")
            )
            checks["planning_uses_cross_level_scope"] = (
                report.get("scope") == "game_history_cross_level"
            )
            checks["boundary_observed"] = (
                report.get("boundary_observations") == 2
            )
            checks["negatives_observed"] = (
                report.get("negative_observations", 0)
                >= report.get("minimum_negatives", 10)
            )
            checks["predicate_action_rejected"] = (
                (blocked.get("first_counterexample") or {}).get("kind")
                == "error"
            )
            checks["history_window_is_level_scoped"] = (
                scoped.get("errors") == []
                and scoped.get("observed_history_consistent") is True
                and scoped.get("scope") == "single_level_diagnostic"
                and scoped.get("ready_for_goal_planning") is False
            )
            checks["stale_level_is_not_ready"] = (
                bool(stale.get("boundary_observations"))
                and stale.get("minimum_boundaries") == 2
                and stale.get("observed_history_consistent") is True
                and stale.get("current_scope_matches") is False
                and stale.get("ready_for_goal_planning") is False
            )
            checks["no_action_executed"] = (
                result.get("action_results", []) == []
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
    }
    output = ROOT / "research" / "ARC3_GOAL_PREDICATE_INTEGRATION.json"
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
