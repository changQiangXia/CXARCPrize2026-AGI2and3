"""Exercise safe-arbiter plus low-confidence Qwen routing on ToolAgent."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from src.arc3_qwen_action_advisor import QwenActionAdvisor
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
QWEN_SOURCE = ROOT / "src" / "arc3_qwen_action_advisor.py"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_SAFE_ARBITER_QWEN_ROUTER_RUNTIME.json"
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

tree_source = __TREE_SOURCE__
qwen_source = __QWEN_SOURCE__
bridge_source = __BRIDGE_SOURCE__

tree_runtime = types.ModuleType("arc3_tree_direction_advisor")
exec(compile(tree_source, "<tree-module>", "exec"), tree_runtime.__dict__)
qwen_runtime = types.ModuleType("arc3_qwen_action_advisor")
exec(compile(qwen_source, "<qwen-module>", "exec"), qwen_runtime.__dict__)

predict_mode = "high"

def fake_tree_load(self):
    self._status["loaded"] = True
    return True

def fake_tree_predict(self, rows):
    assert len(rows) == 4
    if predict_mode == "high":
        return [0.05, 0.15, 0.75, 0.05]
    return [0.40, 0.30, 0.20, 0.10]

tree_runtime.TreeDirectionAdvisor._load = fake_tree_load
tree_runtime.TreeDirectionAdvisor._predict = fake_tree_predict

def fake_qwen_load(self):
    self._status["loaded"] = True
    return True

def fake_qwen_infer(self, prompt, valid_actions):
    return "LEFT", '{"action":"LEFT"}', 0.9

qwen_runtime.QwenActionAdvisor._load = fake_qwen_load
qwen_runtime.QwenActionAdvisor._infer = fake_qwen_infer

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
tree_status = tree_runtime.install(
    "unused-tree-model",
    max_calls_per_game=12,
    max_calls_per_level=4,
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
arbiter_status = tree_runtime.install_safe_arbiter(host)
qwen_status = qwen_runtime.install(
    "unused-qwen-model",
    min_interval_seconds=0,
    max_calls_per_game=3,
    max_calls_per_level=2,
    min_margin=0.3,
    tree_skip_margin=0.25,
    skip_single_control=True,
)
qwen_advisor = host._arc3_qwen_advisor

def make_agent(game):
    obj = object.__new__(host.ToolAgent)
    obj._arc3_tree_game = game
    obj._arc3_qwen_advisor_game = game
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
    return obj

def frame(text, step, level):
    return SimpleNamespace(ascii=text, step=step, level=level)

same = "W" * 64 + "\n" + ("W" + "B" * 62 + "W\n") * 62 + "W" * 64
low_same = (
    "W" * 64
    + "\n"
    + ("W" + "G" + "B" * 61 + "W\n")
    + ("W" + "B" * 62 + "W\n") * 61
    + "W" * 64
)
single_same = (
    "W" * 64
    + "\n"
    + ("W" + "Y" + "B" * 61 + "W\n")
    + ("W" + "B" * 62 + "W\n") * 61
    + "W" * 64
)
changed = "W" * 64 + "\n" + ("W" + "R" * 62 + "W\n") * 62 + "W" * 64
noop_history = [
    SimpleNamespace(frame=frame(same, 0, 1), action="", result={}),
    SimpleNamespace(
        frame=frame(same, 1, 1),
        action="UP",
        result={"gameplay_changed": False},
    ),
]
low_noop_history = [
    SimpleNamespace(frame=frame(low_same, 0, 1), action="", result={}),
    SimpleNamespace(
        frame=frame(low_same, 1, 1),
        action="UP",
        result={"gameplay_changed": False},
    ),
]
single_noop_history = [
    SimpleNamespace(frame=frame(single_same, 0, 1), action="", result={}),
    SimpleNamespace(
        frame=frame(single_same, 1, 1),
        action="UP",
        result={"gameplay_changed": False},
    ),
]
valid = ["ACTION1", "ACTION2", "ACTION3", "ACTION4"]

predict_mode = "high"
high_agent = make_agent("ar25-0c556536")
high_prompt = high_agent._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(same, 1, 1),
    history_entries=noop_history,
    previous_step_summary={},
)
high_tree_prompt = high_agent._system_prompt
high_tree_margin = high_agent._arc3_tree_last_margin

predict_mode = "low"
low_agent = make_agent("tr87-cd924810")
low_prompt = low_agent._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(low_same, 1, 1),
    history_entries=low_noop_history,
    previous_step_summary={},
)
low_tree_prompt = low_agent._system_prompt
low_tree_margin = low_agent._arc3_tree_last_margin

predict_mode = "low"
single_agent = make_agent("sb26-7fbdac44")
single_prompt = single_agent._build_user_prompt(
    2,
    valid_actions=["ACTION5", "ACTION6"],
    current_frame=frame(single_same, 1, 1),
    history_entries=single_noop_history,
    previous_step_summary={},
)

# High-confidence action replacement remains authoritative.
predict_mode = "high"
owner = SimpleNamespace(requests=[])
def step_env(request):
    owner.requests.append(request)
    return {
        "executed": True,
        "executed_count": 1,
        "board_changed": True,
        "gameplay_changed": True,
    }
high_agent.analyze(
    "state.json",
    1,
    valid_actions=valid,
    step_env=step_env,
)

payload = {
    "tree_status": tree_status,
    "arbiter_status": arbiter_status,
    "qwen_status": qwen_status,
    "high_tree_margin": high_tree_margin,
    "low_tree_margin": low_tree_margin,
    "high_tree_prompt": high_tree_prompt,
    "low_tree_prompt": low_tree_prompt,
    "high_prompt_has_qwen": (
        "Local ARC action critic" in high_prompt
    ),
    "low_prompt_has_qwen": (
        "Local ARC action critic" in low_prompt
    ),
    "single_prompt_has_qwen": (
        "Local ARC action critic" in single_prompt
    ),
    "high_prompt_has_tree": (
        "immediate-effect" in high_tree_prompt.lower()
        or "most likely board-changing" in high_tree_prompt.lower()
    ),
    "low_prompt_has_tree": (
        "immediate-effect" in low_tree_prompt.lower()
        or "most likely board-changing" in low_tree_prompt.lower()
    ),
    "request_action": owner.requests[0].get("actions"),
    "qwen_metrics": qwen_advisor._status,
}
print(json.dumps(payload, sort_keys=True))
'''
    code = (
        code.replace(
            "__TREE_SOURCE__",
            repr(build_module_source().split("\n", 1)[1]),
        )
        .replace(
            "__QWEN_SOURCE__",
            repr(QWEN_SOURCE.read_text(encoding="utf-8")),
        )
        .replace(
            "__BRIDGE_SOURCE__",
            repr(SYSTEM_BRIDGE_SOURCE),
        )
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(
            "safe-arbiter Qwen router runtime failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    payload = json.loads(
        [line for line in completed.stdout.splitlines() if line.strip()][-1]
    )
    checks = {
        "tree_installed": payload["tree_status"].get("installed") is True,
        "arbiter_installed": (
            payload["arbiter_status"].get("installed") is True
        ),
        "qwen_installed": (
            payload["qwen_status"].get("installed") is True
        ),
        "high_tree_margin": float(payload["high_tree_margin"]) >= 0.25,
        "low_tree_margin": float(payload["low_tree_margin"]) < 0.25,
        "high_prompt_has_tree": payload["high_prompt_has_tree"] is True,
        "low_prompt_has_tree": payload["low_prompt_has_tree"] is True,
        "high_prompt_skips_qwen": payload["high_prompt_has_qwen"] is False,
        "low_prompt_runs_qwen": payload["low_prompt_has_qwen"] is True,
        "single_control_skips_qwen": (
            payload["single_prompt_has_qwen"] is False
        ),
        "high_confidence_replacement": (
            payload["request_action"] == [{"action": "LEFT"}]
        ),
        "qwen_tree_skip_count": (
            payload["qwen_metrics"].get("tree_confidence_skips") == 1
        ),
        "qwen_inferences": (
            payload["qwen_metrics"].get("inferences") == 1
        ),
        "qwen_single_control_skip_count": (
            payload["qwen_metrics"].get("single_control_skips") == 1
        ),
        "qwen_errors_zero": (
            payload["qwen_metrics"].get("errors") == 0
        ),
    }
    return {
        "schema_version": 1,
        "checks": checks,
        "failed": [
            name for name, passed in checks.items() if not passed
        ],
        "ok": all(checks.values()),
        "qwen_metrics": payload["qwen_metrics"],
        "claim_boundary": (
            "Real ToolAgent class and wrapper order with mocked model "
            "inference. No game or hidden score is measured."
        ),
    }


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
