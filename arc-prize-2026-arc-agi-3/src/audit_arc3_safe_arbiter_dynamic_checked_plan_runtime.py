"""Audit safe-arbiter plus trigger-scoped checked-plan guidance."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from src.build_arc3_agi_boys_tree_effect_prior_candidate import (
    SYSTEM_BRIDGE_SOURCE,
)
from src.build_arc3_agi_boys_tree_effect_safe_arbiter_dynamic_checked_plan_candidate import (
    build_module_source,
)


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = (
    ROOT
    / "research"
    / "work"
    / "the_agi_boys_patched"
    / "ARC3-Inference"
)
DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_SAFE_ARBITER_DYNAMIC_CHECKED_PLAN_RUNTIME.json"
)


def run_checks() -> dict[str, Any]:
    environment = dict(os.environ)
    environment.update(
        {
            "PYTHONPATH": os.pathsep.join(
                [
                    str(HARNESS_ROOT),
                    str(ROOT),
                    environment.get("PYTHONPATH", ""),
                ]
            ),
            "LOCAL_ANALYZER_MODEL_ID": "dummy",
            "INFERENCE_ANALYZER_MODEL": "dummy",
            "ARC3_PERSISTENT_FUNCTIONS": "1",
            "ARC3_PERSISTENT_FUNCTIONS_SCOPE": "game",
            "ARC3_PERSISTENT_FUNCTIONS_IMPORTS": "1",
            "ARC3_AUTO_FRAME_DIFF": "0",
            "ARC3_DIFF_IMAGE": "0",
            "ARC3_LEVEL_INVENTORY": "0",
            "ARC3_ANIMATION_IMAGE": "0",
            "ARC3_ANIMATION_DEATH_IMAGE": "0",
            "ARC3_ANIMATION": "0",
        }
    )
    code = r'''
import functools
import json
import re
import types
from types import SimpleNamespace

module_source = __MODULE_SOURCE__
bridge_source = __BRIDGE_SOURCE__
runtime = types.ModuleType("arc3_dynamic_checked_plan_runtime")
exec(compile(module_source, "<tree-module>", "exec"), runtime.__dict__)

def fake_load(self):
    self._status["loaded"] = True
    return True

def fake_predict(self, rows):
    assert len(rows) == 4
    return [0.05, 0.2, 0.7, 0.1]

runtime.TreeDirectionAdvisor._load = fake_load
runtime.TreeDirectionAdvisor._predict = fake_predict

import inference.agent.tool_agent as host

def simple_analyze(
    self,
    state_path,
    action_num,
    valid_actions=None,
    step_env=None,
    **kwargs,
):
    del state_path, action_num, valid_actions, kwargs
    return step_env(
        {"actions": [{"action": self._audit_next_action}]}
    )

host.ToolAgent.analyze = simple_analyze
tree_status = runtime.install(
    "unused-model-path",
    max_calls_per_game=6,
    max_calls_per_level=2,
    min_interval_seconds=0,
    min_margin=0.04,
    skip_mouse_repeat=True,
    prefer_non_space_second=True,
)
exec(
    compile(bridge_source, "<system-prior-bridge>", "exec"),
    {
        "_sys_functools": functools,
        "_sys_re": re,
        "_sys_agent": host,
    },
)
arbiter_status = runtime.install_safe_arbiter(host)
dynamic_status = runtime.install_checked_plan_dynamic(host)

agent = host.ToolAgent()
base_system_prompt = agent._system_prompt
agent._arc3_tree_game = "synthetic-game"
agent._audit_next_action = "UP"
agent._arc3_tree_last_margin = 0.0
agent._arc3_tree_fallback_action = ""
agent._arc3_tree_previous_action = ""
agent._arc3_tree_previous_noop = False

def frame(text, step, level):
    return SimpleNamespace(ascii=text, step=step, level=level)

same = "W" * 64 + "\n" + ("W" + "B" * 62 + "W\n") * 62 + "W" * 64
changed = "W" * 64 + "\n" + ("W" + "R" * 62 + "W\n") * 62 + "W" * 64
noop_history = [
    SimpleNamespace(frame=frame(same, 0, 1), action="", result={}),
    SimpleNamespace(
        frame=frame(same, 1, 1),
        action="UP",
        result={"gameplay_changed": False},
    ),
]
novel_history = [
    SimpleNamespace(frame=frame(same, 0, 1), action="", result={}),
    SimpleNamespace(
        frame=frame(changed, 1, 1),
        action="UP",
        result={"gameplay_changed": True},
    ),
]
valid = ["ACTION1", "ACTION2", "ACTION3", "ACTION4"]

agent._system_prompt = base_system_prompt
agent._build_user_prompt(
    1,
    valid_actions=valid,
    current_frame=frame(changed, 0, 1),
    history_entries=[],
    previous_step_summary={},
)
plain_system = agent._system_prompt

agent._system_prompt = base_system_prompt
agent._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(same, 1, 1),
    history_entries=noop_history,
    previous_step_summary={},
)
triggered_system = agent._system_prompt
triggered_fallback = agent._arc3_tree_fallback_action

agent._system_prompt = base_system_prompt
agent._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(changed, 1, 1),
    history_entries=novel_history,
    previous_step_summary={},
)
novel_system = agent._system_prompt
novel_fallback = agent._arc3_tree_fallback_action

agent._system_prompt = base_system_prompt
agent._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(same, 1, 1),
    history_entries=noop_history,
    previous_step_summary={},
)

class Owner:
    def __init__(self):
        self.requests = []

    def step_env(self, request):
        self.requests.append(request)
        return {
            "executed": True,
            "executed_count": 1,
            "board_changed": True,
            "gameplay_changed": True,
        }

owner = Owner()
agent.analyze("state.json", 1, valid_actions=valid, step_env=owner.step_env)
advisor = host._arc3_tree_advisor
print(json.dumps({
    "tree_status": tree_status,
    "arbiter_status": arbiter_status,
    "dynamic_status": dynamic_status,
    "base_system_prompt": base_system_prompt,
    "plain_system": plain_system,
    "triggered_system": triggered_system,
    "triggered_fallback": triggered_fallback,
    "novel_system": novel_system,
    "novel_fallback": novel_fallback,
    "request": owner.requests[0],
    "retained_sources": agent._retained_sources(),
    "safe_replacement_count": advisor._status.get(
        "safe_arbiter_replacements", 0
    ),
    "safe_error_count": advisor._status.get(
        "safe_arbiter_errors", 0
    ),
}, sort_keys=True))
'''
    code = code.replace(
        "__MODULE_SOURCE__",
        repr(build_module_source().split("\n", 1)[1]),
    ).replace(
        "__BRIDGE_SOURCE__",
        repr(SYSTEM_BRIDGE_SOURCE),
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(
            "dynamic checked-plan runtime failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    payload = json.loads(
        [line for line in completed.stdout.splitlines() if line.strip()][-1]
    )
    guidance = (
        "checked_plan(actions, expectations, observe"
    )
    payload["checks"] = {
        "tree_installed": payload["tree_status"].get("installed") is True,
        "arbiter_installed": (
            payload["arbiter_status"].get("installed") is True
        ),
        "dynamic_helper_installed": (
            payload["dynamic_status"].get("installed") is True
        ),
        "plain_prompt_has_no_checked_plan": (
            guidance not in payload["plain_system"]
        ),
        "triggered_prompt_has_checked_plan": (
            guidance in payload["triggered_system"]
        ),
        "triggered_prior_present": (
            "Highest immediate-effect candidates: LEFT, DOWN"
            in payload["triggered_system"]
        ),
        "triggered_fallback_left": (
            payload["triggered_fallback"] == "LEFT"
        ),
        "novel_prompt_has_no_checked_plan": (
            guidance not in payload["novel_system"]
        ),
        "novel_clears_prior": (
            "Highest immediate-effect candidates"
            not in payload["novel_system"]
        ),
        "novel_fallback_cleared": payload["novel_fallback"] == "",
        "high_confidence_override": (
            payload["request"].get("actions")
            == [{"action": "LEFT"}]
        ),
        "replacement_count_exact": (
            payload["safe_replacement_count"] == 1
        ),
        "safe_errors_zero": payload["safe_error_count"] == 0,
        "helper_retained": any(
            "def checked_plan(actions, expectations, observe"
            in source
            for source in payload["retained_sources"]
        ),
    }
    payload["ok"] = all(payload["checks"].values())
    payload["claim_boundary"] = (
        "One real ToolAgent instance with production wrappers and a minimal "
        "analyze/step harness. No model or game is run."
    )
    return payload


def main() -> None:
    report = run_checks()
    DEFAULT_OUTPUT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
