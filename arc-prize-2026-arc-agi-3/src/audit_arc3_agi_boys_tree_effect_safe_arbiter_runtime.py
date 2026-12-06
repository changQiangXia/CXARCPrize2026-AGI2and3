"""Exercise the safe arbiter against the real AGI Boys ToolAgent class."""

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
from src.build_arc3_agi_boys_tree_effect_safe_arbiter_candidate import (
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
    / "ARC3_AGI_BOYS_TREE_EFFECT_SAFE_ARBITER_RUNTIME.json"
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
runtime = types.ModuleType("arc3_safe_arbiter_runtime_check")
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
status = runtime.install(
    "unused-model-path",
    max_calls_per_game=6,
    max_calls_per_level=2,
    min_interval_seconds=0,
    min_margin=0.04,
    skip_mouse_repeat=True,
    prefer_non_space_second=True,
)
bridge_namespace = {
    "_sys_functools": functools,
    "_sys_re": re,
    "_sys_agent": host,
}
exec(
    compile(bridge_source, "<system-prior-bridge>", "exec"),
    bridge_namespace,
)
arbiter_status = runtime.install_safe_arbiter(host)

obj = object.__new__(host.ToolAgent)
obj._arc3_tree_game = "synthetic-game"
obj._audit_next_action = "UP"
obj._pending_wm_rebuild_reason = ""
obj._pending_wm_revise_reason = ""
obj._wm_revise_hint_shown = False
obj._turns_without_wm_update = 0
obj._last_action_gameplay_changed = False
obj._summarized_knowledge = {}
obj._auto_diff_prev_frame = None
obj._cur_level_start_frame = None
obj._prev_level_start_frame = None
obj._system_prompt = "BASE SYSTEM PROMPT"
obj._arc3_tree_last_margin = 0.0
obj._arc3_tree_fallback_action = ""
obj._arc3_tree_previous_action = ""
obj._arc3_tree_previous_noop = False
obj._build_user_prompt = host.ToolAgent._build_user_prompt.__get__(
    obj,
    type(obj),
)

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
prompt = obj._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(same, 1, 1),
    history_entries=noop_history,
    previous_step_summary={},
)
triggered_system = obj._system_prompt
triggered_fallback = obj._arc3_tree_fallback_action
triggered_margin = obj._arc3_tree_last_margin
novel = obj._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(changed, 1, 1),
    history_entries=novel_history,
    previous_step_summary={},
)
novel_system = obj._system_prompt
novel_fallback = obj._arc3_tree_fallback_action

# Restore the high-margin no-op prompt for the action-level arbiter.
prompt = obj._build_user_prompt(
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
obj.analyze("state.json", 1, valid_actions=valid, step_env=owner.step_env)
advisor = host._arc3_tree_advisor
payload = {
    "status": status,
    "arbiter_status": arbiter_status,
    "triggered_system_prompt": triggered_system,
    "triggered_fallback": triggered_fallback,
    "triggered_margin": triggered_margin,
    "novel_system_prompt": novel_system,
    "novel_fallback": novel_fallback,
    "request": owner.requests[0],
    "high_confidence_count": advisor._status.get(
        "safe_arbiter_high_confidence",
        0,
    ),
    "replacement_count": advisor._status.get(
        "safe_arbiter_replacements",
        0,
    ),
    "error_count": advisor._status.get(
        "safe_arbiter_errors",
        0,
    ),
}
print(json.dumps(payload, sort_keys=True))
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
            "safe-arbiter host runtime failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    payload = json.loads(
        [line for line in completed.stdout.splitlines() if line.strip()][-1]
    )
    payload["checks"] = {
        "advisor_installed": payload["status"].get("installed") is True,
        "arbiter_installed": (
            payload["arbiter_status"].get("installed") is True
        ),
        "triggered_system_prior_present": (
            "Highest immediate-effect candidates: LEFT, DOWN"
            in payload["triggered_system_prompt"]
        ),
        "triggered_fallback_is_top1": (
            payload["triggered_fallback"] == "LEFT"
        ),
        "triggered_margin_high_confidence": (
            float(payload["triggered_margin"]) >= 0.25
        ),
        "novel_removes_fallback": (
            payload["novel_fallback"] == ""
            and "Highest immediate-effect candidates"
            not in payload["novel_system_prompt"]
        ),
        "different_action_replaced_with_top1": (
            payload["request"].get("actions")
            == [{"action": "LEFT"}]
        ),
        "high_confidence_count_exact": (
            payload["high_confidence_count"] == 1
        ),
        "replacement_count_exact": payload["replacement_count"] == 1,
        "errors_zero": payload["error_count"] == 0,
    }
    payload["ok"] = all(payload["checks"].values())
    payload["claim_boundary"] = (
        "Actual AGI Boys ToolAgent prompt and class contracts with a "
        "minimal analyze/step harness. It does not run a game."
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
