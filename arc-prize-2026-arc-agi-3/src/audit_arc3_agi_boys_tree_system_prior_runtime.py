"""Exercise the AGI Boys system-message tree-prior bridge."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from src.build_arc3_agi_boys_tree_system_prior_candidate import (
    SYSTEM_BRIDGE_SOURCE,
)


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = ROOT / "research" / "work" / "the_agi_boys_patched" / "ARC3-Inference"
MODULE_PATH = ROOT / "src" / "arc3_tree_direction_advisor_modality.py"
DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_AGI_BOYS_TREE_SYSTEM_PRIOR_HOST_RUNTIME.json"
)


def run_checks(
    *,
    advisor_source: str | None = None,
    bridge_source: str = SYSTEM_BRIDGE_SOURCE,
    expected_prior: str = (
        "A private runtime prior ranks LEFT, then DOWN."
    ),
    prior_marker: str = "A private runtime prior",
    mock_probabilities: tuple[float, float, float, float] = (
        0.1,
        0.3,
        0.5,
        0.1,
    ),
) -> dict[str, Any]:
    if advisor_source is None:
        advisor_source = MODULE_PATH.read_text(encoding="utf-8")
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

advisor_source = __ADVISOR_SOURCE__
bridge_source = __BRIDGE_SOURCE__
runtime = types.ModuleType("arc3_agi_boys_tree_system_prior_check")
exec(compile(advisor_source, "<tree-advisor>", "exec"), runtime.__dict__)

def fake_load(self):
    self._status["loaded"] = True
    return True

def fake_predict(self, rows):
    assert len(rows) == 4
    return __MOCK_PROBABILITIES__

runtime.TreeDirectionAdvisor._load = fake_load
runtime.TreeDirectionAdvisor._predict = fake_predict

import inference.agent.tool_agent as host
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

obj = object.__new__(host.ToolAgent)
obj._arc3_tree_game = "synthetic-game"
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
mouse_history = [
    SimpleNamespace(frame=frame(same, 0, 1), action="", result={}),
    SimpleNamespace(
        frame=frame(same, 1, 1),
        action="MOUSE(ROW=1, COL=1)",
        result={"gameplay_changed": False},
    ),
]
valid = ["ACTION1", "ACTION2", "ACTION3", "ACTION4"]
triggered = obj._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(same, 1, 1),
    history_entries=noop_history,
    previous_step_summary={},
)
triggered_system = obj._system_prompt
summary_triggered = obj._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(same, 1, 1),
    history_entries=noop_history,
    previous_step_summary={
        "executed_count": 1,
        "executed_actions": ["UP"],
        "board_changed": False,
        "gameplay_changed": False,
    },
)
summary_system = obj._system_prompt
novel = obj._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(changed, 1, 1),
    history_entries=novel_history,
    previous_step_summary={},
)
novel_system = obj._system_prompt
mouse_skipped = obj._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(same, 1, 1),
    history_entries=mouse_history,
    previous_step_summary={},
)
mouse_system = obj._system_prompt
status_obj = host._arc3_tree_advisor
payload = {
    "status": status,
    "triggered_user_prompt": triggered,
    "triggered_system_prompt": triggered_system,
    "novel_system_prompt": novel_system,
    "mouse_system_prompt": mouse_system,
    "triggered_system_injection": (
        __EXPECTED_PRIOR__
        in triggered_system
    ),
    "summary_system_injection": (
        __EXPECTED_PRIOR__
        in summary_system
    ),
    "user_prior_absent": (
        "Local counterfactual direction prior"
        not in triggered
    ),
    "novel_removes_prior": (
        __PRIOR_MARKER__ not in novel_system
    ),
    "mouse_last_skipped": (
        __PRIOR_MARKER__ not in mouse_system
    ),
    "base_system_preserved": (
        triggered_system.startswith("BASE SYSTEM PROMPT")
        and novel_system == "BASE SYSTEM PROMPT"
    ),
    "valid_actions_preserved": (
        "Valid actions right now: UP, DOWN, LEFT, RIGHT."
        in triggered
    ),
    "tool_instruction_preserved": "Only tool: `python`." in triggered,
    "inference_count": status_obj._status["inferences"],
    "injection_count": status_obj._status["injected"],
}
print(json.dumps(payload, sort_keys=True))
'''
    code = code.replace(
        "__ADVISOR_SOURCE__",
        repr(advisor_source),
    ).replace(
        "__BRIDGE_SOURCE__",
        repr(bridge_source),
    ).replace(
        "__EXPECTED_PRIOR__",
        repr(expected_prior),
    ).replace(
        "__PRIOR_MARKER__",
        repr(prior_marker),
    ).replace(
        "__MOCK_PROBABILITIES__",
        repr(list(mock_probabilities)),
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
            "AGI Boys system-prior runtime failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    payload = json.loads(
        [line for line in completed.stdout.splitlines() if line.strip()][-1]
    )
    payload["checks"] = {
        "installed": payload["status"].get("installed") is True,
        "triggered_system_injection": payload[
            "triggered_system_injection"
        ],
        "summary_system_injection": payload[
            "summary_system_injection"
        ],
        "user_prior_absent": payload["user_prior_absent"],
        "novel_removes_prior": payload["novel_removes_prior"],
        "mouse_last_skipped": payload["mouse_last_skipped"],
        "base_system_preserved": payload["base_system_preserved"],
        "valid_actions_preserved": payload[
            "valid_actions_preserved"
        ],
        "tool_instruction_preserved": payload[
            "tool_instruction_preserved"
        ],
        "inference_adopted": payload["inference_count"] == 1,
        "injection_adopted": payload["injection_count"] == 2,
    }
    payload["ok"] = all(payload["checks"].values())
    payload["claim_boundary"] = (
        "Actual AGI Boys ToolAgent host with mocked tree probabilities. "
        "No game or hidden score is measured."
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
