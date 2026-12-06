"""Exercise the H87 Qwen advisor wrapper in the real ToolAgent host."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from src.arc3_qwen_action_advisor import QwenActionAdvisor


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"
MODULE_PATH = ROOT / "src" / "arc3_qwen_action_advisor.py"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_QWEN_ADVISOR_RUNTIME.json"


def run_checks() -> dict[str, Any]:
    environment = dict(os.environ)
    environment["PYTHONPATH"] = os.pathsep.join(
        filter(
            None,
            [
                str(HARNESS_ROOT),
                str(ROOT),
                environment.get("PYTHONPATH", ""),
            ],
        )
    )
    module_source = MODULE_PATH.read_text(encoding="utf-8")
    code = r'''
import json
import tempfile
import types
from types import SimpleNamespace

advisor_source = __ADVISOR_SOURCE__
runtime = types.ModuleType("arc3_qwen_advisor_runtime_check")
exec(compile(advisor_source, "<qwen-advisor-runtime>", "exec"), runtime.__dict__)
real_load = runtime.QwenActionAdvisor._load

def fake_load(self):
    self._status["loaded"] = True
    return True

def fake_infer(self, prompt, valid_actions):
    assert "Current 64x64 color grid" in prompt
    action = "LEFT" if "LEFT" in valid_actions else valid_actions[0]
    return action, json.dumps({"action": action}), 0.9

runtime.QwenActionAdvisor._load = fake_load
runtime.QwenActionAdvisor._infer = fake_infer

import inference.agent.tool_agent as agent

base_prompt = (
    "The code executed 1 action. Current state: step 2, level 1. "
    "Valid actions right now: UP, DOWN, LEFT, RIGHT.\n"
    "Only tool: `python`."
)
agent.ToolAgent._build_user_prompt = (
    lambda self, action_num, **kwargs: base_prompt
)
agent.ToolAgent.__init__ = (
    lambda self: setattr(self, "game_id", "synthetic-game")
)

temporary = tempfile.TemporaryDirectory()
status = runtime.install(
    "unused-model-path-because-load-is-mocked",
    min_interval_seconds=0,
)

def frame(text, step, level=1):
    return SimpleNamespace(ascii=text, step=step, level=level)

same = "WWW\nWBW\nWWW"
changed = "WRW\nWBW\nWWW"
noop_history = [
    SimpleNamespace(frame=frame(same, 0), action="", result={}),
    SimpleNamespace(
        frame=frame(same, 1),
        action="UP",
        result={"gameplay_changed": False},
    ),
]
novel_history = [
    SimpleNamespace(frame=frame(same, 0), action="", result={}),
    SimpleNamespace(
        frame=frame(changed, 1),
        action="UP",
        result={"gameplay_changed": True},
    ),
]
obj = agent.ToolAgent()
triggered_prompt = obj._build_user_prompt(
    2,
    valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
    current_frame=frame(same, 1),
    history_entries=noop_history,
    previous_step_summary={},
)
novel_prompt = obj._build_user_prompt(
    2,
    valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
    current_frame=frame(changed, 1),
    history_entries=novel_history,
    previous_step_summary={},
)
summary_only_prompt = obj._build_user_prompt(
    2,
    valid_actions=["ACTION1", "ACTION2", "ACTION3", "ACTION4"],
    current_frame=frame(changed, 1),
    history_entries=novel_history,
    previous_step_summary={"board_changed": False, "gameplay_changed": False},
)
status_obj = agent._arc3_qwen_advisor
runtime.QwenActionAdvisor._load = real_load
failed = runtime.QwenActionAdvisor("/definitely/missing/model")
failed_result = failed.advise(
    game="synthetic",
    current_frame=frame(same, 1),
    entries=noop_history,
    valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
)
payload = {
    "status": status,
    "triggered_prompt": triggered_prompt,
    "novel_prompt": novel_prompt,
    "summary_only_prompt": summary_only_prompt,
    "advisor_line_present": "Local ARC action critic" in triggered_prompt,
    "advisor_action_exact": "consider LEFT" in triggered_prompt,
    "novel_not_injected": "Local ARC action critic" not in novel_prompt,
    "summary_noop_injected": "Local ARC action critic" in summary_only_prompt,
    "scoring_prompt_preserved": "Valid actions right now" in triggered_prompt,
    "trigger_count": status_obj._status["triggers"],
    "advise_calls": status_obj._status["advise_calls"],
    "inference_count": status_obj._status["inferences"],
    "missing_model_fail_open": failed_result["status"] == "load_error",
    "missing_model_did_not_raise": isinstance(failed_result, dict),
    "missing_model_result": failed_result,
}
temporary.cleanup()
print(json.dumps(payload, sort_keys=True))
'''
    code = code.replace("__ADVISOR_SOURCE__", repr(module_source))
    completed = subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=45,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(
            "Qwen advisor runtime check failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    payload = json.loads(
        [line for line in completed.stdout.splitlines() if line.strip()][-1]
    )
    payload["checks"] = {
        "installed": payload["status"].get("installed") is True,
        "triggered_injection": payload["advisor_line_present"] is True,
        "action_exact": payload["advisor_action_exact"] is True,
        "novel_not_injected": payload["novel_not_injected"] is True,
        "summary_noop_trigger": payload["summary_noop_injected"] is True,
        "base_prompt_preserved": payload["scoring_prompt_preserved"] is True,
        "inference_adopted": payload["inference_count"] == 2,
        "instance_wrapper_bound": payload["advise_calls"] == 3,
        "fail_open": payload["missing_model_fail_open"] is True,
    }
    payload["module_sha256"] = __import__("hashlib").sha256(
        MODULE_PATH.read_bytes()
    ).hexdigest()
    payload["ok"] = all(payload["checks"].values())
    payload["claim_boundary"] = (
        "Real ToolAgent prompt wrapper with mocked model inference. "
        "No game, hidden score, or production model behavior is measured."
    )
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = run_checks()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
