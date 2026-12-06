"""Exercise the switch matrix for the ARC3 epistemic factorial."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "research" / "work" / "dprime-base" / "ARC3-Inference"
for path in (ROOT, VENDOR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from src.arc3_episodic_controller import (
    patch_sandbox_source as patch_episodic_sandbox,
)
from src.arc3_epistemic_controller import (
    EpistemicConfig,
    patch_sandbox_source as patch_epistemic_sandbox,
)


OUTPUT_ROOT = ROOT / "kaggle_kernels" / "epistemic_factorial"
SWITCH_TO_TOOL = {
    "ARC3_EPISTEMIC_ROLES": "roles",
    "ARC3_EPISTEMIC_GOALS": "goals",
    "ARC3_EPISTEMIC_ROUTING": "routing",
    "ARC3_EPISTEMIC_SUPERVISOR": "supervisor",
    "ARC3_EPISTEMIC_CANDIDATES": "candidates",
    "ARC3_EPISTEMIC_WORLD_MODEL": "world_model",
    "ARC3_EPISTEMIC_EFFECT_MODEL": "effect_model",
    "ARC3_EPISTEMIC_CLICK_MODEL": "click_model",
}
SWITCHES = (
    "ARC3_EPISTEMIC_CONTROLLER",
    *SWITCH_TO_TOOL,
)


def _frame(grid: list[list[int]], step: int) -> dict[str, Any]:
    return {
        "ascii": "",
        "step": step,
        "level": 1,
        "shape": [len(grid), len(grid[0])],
        "grid": grid,
    }


def _state() -> dict[str, Any]:
    before = [[0 for _ in range(9)] for _ in range(9)]
    before[4][2] = 1
    before[2][6] = 2
    after = [row[:] for row in before]
    after[4][2] = 0
    after[4][3] = 1
    return {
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


def _as_bool(value: str) -> bool:
    return str(value).strip().lower() not in {"0", "false", "off", "no"}


def main() -> None:
    from inference.agent import python_tool_sandbox

    original_bootstrap = python_tool_sandbox._SANDBOX_BOOTSTRAP
    original_env = {key: os.environ.get(key) for key in SWITCHES}
    arms: dict[str, Any] = {}
    try:
        for arm_dir in sorted(
            path
            for path in OUTPUT_ROOT.iterdir()
            if path.is_dir() and (path / "candidate_manifest.json").exists()
        ):
            manifest = json.loads(
                (arm_dir / "candidate_manifest.json").read_text(
                    encoding="utf-8"
                )
            )
            switches = manifest["switches"]
            for key in SWITCHES:
                os.environ[key] = switches[key]
            controller_enabled = _as_bool(
                switches["ARC3_EPISTEMIC_CONTROLLER"]
            )
            checks: dict[str, bool] = {
                "controller_switch_matches_expected": (
                    controller_enabled == (arm_dir.name != "control")
                )
            }
            if not controller_enabled:
                python_tool_sandbox._SANDBOX_BOOTSTRAP = patch_episodic_sandbox(
                    original_bootstrap
                )
                checks["control_keeps_frontier_sandbox"] = (
                    'runtime_globals["history_search"]'
                    in python_tool_sandbox._SANDBOX_BOOTSTRAP
                )
                checks["control_has_no_epistemic_tools"] = (
                    'runtime_globals["object_roles"]'
                    not in python_tool_sandbox._SANDBOX_BOOTSTRAP
                )
            else:
                epistemic_config = EpistemicConfig(
                    enabled=controller_enabled,
                    roles=_as_bool(switches["ARC3_EPISTEMIC_ROLES"]),
                    goals=_as_bool(switches["ARC3_EPISTEMIC_GOALS"]),
                    routing=_as_bool(switches["ARC3_EPISTEMIC_ROUTING"]),
                    supervisor=_as_bool(
                        switches["ARC3_EPISTEMIC_SUPERVISOR"]
                    ),
                    candidates=_as_bool(
                        switches["ARC3_EPISTEMIC_CANDIDATES"]
                    ),
                    world_model=_as_bool(
                        switches["ARC3_EPISTEMIC_WORLD_MODEL"]
                    ),
                    effect_model=_as_bool(
                        switches["ARC3_EPISTEMIC_EFFECT_MODEL"]
                    ),
                    click_model=_as_bool(
                        switches["ARC3_EPISTEMIC_CLICK_MODEL"]
                    ),
                )
                python_tool_sandbox._SANDBOX_BOOTSTRAP = (
                    patch_epistemic_sandbox(
                        patch_episodic_sandbox(original_bootstrap),
                        epistemic_config,
                    )
                )
                result = python_tool_sandbox.run_sandboxed_python(
                    code=(
                        "statuses = {\n"
                        "  'roles': object_roles(),\n"
                        "  'goals': goal_hypotheses(),\n"
                        "  'routing': hierarchical_lookup('RIGHT'),\n"
                        "  'routes': route_table(),\n"
                        "  'retrieval': retrieve_similar_objects(),\n"
                        "  'supervisor': supervisor_status(),\n"
                        "  'candidates': candidate_actions(limit=3),\n"
                        "  'world_model': validate_world_model(lambda g, a, l: None),\n"
                        "  'effect_model': counterfactual_effect_scores(limit=5),\n"
                        "  'click_model': counterfactual_click_scores(limit=5),\n"
                        "}\n"
                        "result = {k: bool(v.get('enabled')) for k, v in statuses.items()}\n"
                    ),
                    timeout_seconds=10,
                    initial_state=_state(),
                    action_handler=lambda *_args, **_kwargs: {},
                )
                checks["sandbox_execution_ok"] = result.get("error") == ""
                statuses = result.get("result") or {}
                for environment_switch, tool_name in SWITCH_TO_TOOL.items():
                    if tool_name == "routing":
                        checks["route_table_switch_matches"] = (
                            bool(statuses.get("routes"))
                            == _as_bool(switches[environment_switch])
                        )
                        checks["retrieval_switch_matches"] = (
                            bool(statuses.get("retrieval"))
                            == _as_bool(switches[environment_switch])
                        )
                    checks[f"{tool_name}_switch_matches"] = (
                        statuses.get(tool_name)
                        == _as_bool(switches[environment_switch])
                    )
                checks["no_action_executed"] = (
                    result.get("action_results", []) == []
                )
            arms[arm_dir.name] = {
                "checks": checks,
                "failed": [name for name, ok in checks.items() if not ok],
                "ok": all(checks.values()),
                "switches": switches,
            }
    finally:
        python_tool_sandbox._SANDBOX_BOOTSTRAP = original_bootstrap
        for key, value in original_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "arms": arms,
        "failed": [
            name for name, item in arms.items() if not item["ok"]
        ],
        "ok": len(arms) == 6 and all(item["ok"] for item in arms.values()),
    }
    output = ROOT / "research" / "ARC3_EPISTEMIC_FACTORIAL_INTEGRATION.json"
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
