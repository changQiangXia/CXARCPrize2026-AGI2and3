"""Exercise the tree advisor against the actual AGI Boys ToolAgent prompt host."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = ROOT / "research" / "work" / "the_agi_boys_patched" / "ARC3-Inference"
MODULE_PATH = ROOT / "src" / "arc3_tree_direction_advisor_modality.py"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_AGI_BOYS_TREE_HOST_RUNTIME_20261030.json"
)


def run_checks() -> dict[str, Any]:
    environment = dict(os.environ)
    environment.update(
        {
            "PYTHONPATH": os.pathsep.join(
                [str(HARNESS_ROOT), str(ROOT), environment.get("PYTHONPATH", "")]
            ),
            "ARC3_AUTO_FRAME_DIFF": "0",
            "ARC3_DIFF_IMAGE": "0",
            "ARC3_LEVEL_INVENTORY": "0",
            "ARC3_ANIMATION_IMAGE": "0",
            "ARC3_ANIMATION_DEATH_IMAGE": "0",
            "ARC3_ANIMATION": "0",
        }
    )
    advisor_source = MODULE_PATH.read_text(encoding="utf-8")
    code = r'''
import json
import types
from types import SimpleNamespace

advisor_source = __ADVISOR_SOURCE__
runtime = types.ModuleType("arc3_agi_boys_tree_host_check")
exec(compile(advisor_source, "<tree-advisor-host>", "exec"), runtime.__dict__)

real_load = runtime.TreeDirectionAdvisor._load

def fake_load(self):
    self._status["loaded"] = True
    return True

def fake_predict(self, rows):
    assert len(rows) == 4
    return [0.1, 0.3, 0.5, 0.1]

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

def frame(text, step, level):
    return SimpleNamespace(
        ascii=text,
        step=step,
        level=level,
    )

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
novel = obj._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(changed, 1, 1),
    history_entries=novel_history,
    previous_step_summary={},
)
mouse_skipped = obj._build_user_prompt(
    2,
    valid_actions=valid,
    current_frame=frame(same, 1, 1),
    history_entries=mouse_history,
    previous_step_summary={},
)
status_obj = host._arc3_tree_advisor
runtime.TreeDirectionAdvisor._load = real_load
missing = runtime.TreeDirectionAdvisor("/definitely/missing-model.json")
missing_result = missing.advise(
    game="synthetic-game",
    current_frame=frame(same, 1, 1),
    entries=noop_history,
    valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
)
payload = {
    "status": status,
    "triggered_prompt": triggered,
    "summary_triggered_prompt": summary_triggered,
    "novel_prompt": novel,
    "mouse_skipped_prompt": mouse_skipped,
    "triggered": "Local counterfactual direction prior" in triggered,
    "summary_triggered": (
        "Local counterfactual direction prior" in summary_triggered
    ),
    "top2_exact": "prefer LEFT, then DOWN" in triggered,
    "novel_not_injected": "Local counterfactual direction prior" not in novel,
    "mouse_last_skipped": (
        "Local counterfactual direction prior" not in mouse_skipped
    ),
    "valid_actions_preserved": "Valid actions right now: UP, DOWN, LEFT, RIGHT." in triggered,
    "tool_instruction_preserved": "Only tool: `python`." in triggered,
    "inference_count": status_obj._status["inferences"],
    "injection_count": status_obj._status["injected"],
    "missing_model_fail_open": missing_result.get("status") == "load_error",
}
print(json.dumps(payload, sort_keys=True))
'''
    code = code.replace("__ADVISOR_SOURCE__", repr(advisor_source))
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
            "AGI Boys tree host runtime failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    payload = json.loads(
        [line for line in completed.stdout.splitlines() if line.strip()][-1]
    )
    payload["checks"] = {
        "installed": payload["status"].get("installed") is True,
        "triggered_injection": payload["triggered"] is True,
        "summary_triggered_injection": payload["summary_triggered"] is True,
        "top2_exact": payload["top2_exact"] is True,
        "novel_not_injected": payload["novel_not_injected"] is True,
        "mouse_last_skipped": payload["mouse_last_skipped"] is True,
        "valid_actions_preserved": payload["valid_actions_preserved"] is True,
        "tool_instruction_preserved": payload["tool_instruction_preserved"] is True,
        "inference_adopted": payload["inference_count"] == 1,
        "injection_adopted": payload["injection_count"] == 2,
        "fail_open": payload["missing_model_fail_open"] is True,
    }
    payload["module_sha256"] = __import__("hashlib").sha256(
        MODULE_PATH.read_bytes()
    ).hexdigest()
    payload["ok"] = all(payload["checks"].values())
    payload["claim_boundary"] = (
        "Actual AGI Boys ToolAgent prompt host with mocked tree probabilities. "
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
