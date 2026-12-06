"""Exercise the counterfactual advisor wrapper in the real ToolAgent host."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"
MODULE_PATH = ROOT / "src" / "arc3_counterfactual_direction_advisor.py"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_COUNTERFACTUAL_ADVISOR_RUNTIME.json"
)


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
import types
from types import SimpleNamespace

advisor_source = __ADVISOR_SOURCE__
runtime = types.ModuleType("arc3_counterfactual_runtime_check")
exec(compile(advisor_source, "<counterfactual-advisor-runtime>", "exec"), runtime.__dict__)

real_load = runtime.CounterfactualDirectionAdvisor._load

def fake_load(self):
    self._status["loaded"] = True
    return True

def fake_rank(self, prompt, valid_actions):
    assert "row:colorxcount" in prompt
    return ["LEFT", "DOWN", "RIGHT"], {"LEFT": 0.5, "DOWN": 0.3, "RIGHT": 0.2}, 0.2

runtime.CounterfactualDirectionAdvisor._load = fake_load
runtime.CounterfactualDirectionAdvisor._rank = fake_rank

import inference.agent.tool_agent as agent
base_prompt = (
    "The code executed 1 action. Current state: step 2, level 1. "
    "Valid actions right now: UP, DOWN, LEFT, RIGHT.\n"
    "Only tool: `python`."
)
agent.ToolAgent._build_user_prompt = lambda self, action_num, **kwargs: base_prompt
agent.ToolAgent.__init__ = lambda self: setattr(self, "game_id", "synthetic-game")
status = runtime.install("unused-model-path", min_interval_seconds=0, min_margin=0.01)

def frame(text, step):
    return SimpleNamespace(ascii=text, step=step, level=1)

same = "WWW\nWBW\nWWW"
changed = "WRW\nWBW\nWWW"
noop_history = [
    SimpleNamespace(frame=frame(same, 0), action="", result={}),
    SimpleNamespace(frame=frame(same, 1), action="UP", result={"gameplay_changed": False}),
]
novel_history = [
    SimpleNamespace(frame=frame(same, 0), action="", result={}),
    SimpleNamespace(frame=frame(changed, 1), action="UP", result={"gameplay_changed": True}),
]
obj = agent.ToolAgent()
triggered = obj._build_user_prompt(
    2,
    valid_actions=["ACTION1", "ACTION2", "ACTION3", "ACTION4"],
    current_frame=frame(same, 1),
    history_entries=noop_history,
    previous_step_summary={},
)
novel = obj._build_user_prompt(
    2,
    valid_actions=["ACTION1", "ACTION2", "ACTION3", "ACTION4"],
    current_frame=frame(changed, 1),
    history_entries=novel_history,
    previous_step_summary={},
)
status_obj = agent._arc3_counterfactual_advisor
runtime.CounterfactualDirectionAdvisor._load = real_load
failed = runtime.CounterfactualDirectionAdvisor("/definitely/missing/model")
failed_result = failed.advise(
    game="synthetic",
    current_frame=frame(same, 1),
    entries=noop_history,
    valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
)
payload = {
    "status": status,
    "triggered_prompt": triggered,
    "novel_prompt": novel,
    "line_present": "Local counterfactual direction prior" in triggered,
    "top2_exact": "prefer LEFT, then DOWN" in triggered,
    "novel_not_injected": "Local counterfactual direction prior" not in novel,
    "base_prompt_preserved": "Valid actions right now" in triggered,
    "inference_count": status_obj._status["inferences"],
    "injection_count": status_obj._status["injected"],
    "missing_model_did_not_raise": isinstance(failed_result, dict),
    "missing_model_fail_open": failed_result.get("status") == "load_error",
}
print(json.dumps(payload, sort_keys=True))
'''
    code = code.replace("__ADVISOR_SOURCE__", repr(module_source))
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
            "counterfactual advisor runtime check failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    payload = json.loads(
        [line for line in completed.stdout.splitlines() if line.strip()][-1]
    )
    payload["checks"] = {
        "installed": payload["status"].get("installed") is True,
        "triggered_injection": payload["line_present"] is True,
        "top2_exact": payload["top2_exact"] is True,
        "novel_not_injected": payload["novel_not_injected"] is True,
        "base_prompt_preserved": payload["base_prompt_preserved"] is True,
        "inference_adopted": payload["inference_count"] == 1,
        "injection_adopted": payload["injection_count"] == 1,
        "fail_open": payload["missing_model_fail_open"] is True,
    }
    payload["module_sha256"] = __import__("hashlib").sha256(
        MODULE_PATH.read_bytes()
    ).hexdigest()
    payload["ok"] = all(payload["checks"].values())
    payload["claim_boundary"] = (
        "Real ToolAgent prompt wrapper with mocked ranker. "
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
