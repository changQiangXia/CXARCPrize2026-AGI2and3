"""Exercise the strategy-audit wrapper against the real AGI Boys host."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = ROOT / "research" / "work" / "the_agi_boys_patched" / "ARC3-Inference"
MODULE_PATH = ROOT / "src" / "arc3_strategy_audit.py"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_AGI_BOYS_STRATEGY_AUDIT_RUNTIME_20261030.json"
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
            "ARC3_STRATEGY_AUDIT_STATUS_PATH": (
                "/tmp/arc3_strategy_audit_runtime_status.json"
            ),
        }
    )
    module_source = MODULE_PATH.read_text(encoding="utf-8")
    code = r'''
import json
import time
import types
from types import SimpleNamespace

module_source = __MODULE_SOURCE__
runtime = types.ModuleType("arc3_strategy_audit_host_check")
exec(compile(module_source, "<strategy-audit-host>", "exec"), runtime.__dict__)

import inference.agent.tool_agent as host

def dummy_analyze(
    self,
    state_path,
    action_num,
    valid_actions=None,
    step_env=None,
    transcript_path=None,
    analysis_step=None,
    runtime_state_source=None,
):
    return self._build_user_prompt(
        action_num,
        valid_actions=valid_actions,
        current_frame=getattr(runtime_state_source(), "current_frame", None),
        history_entries=[],
        previous_step_summary={},
    )

host.ToolAgent.analyze = dummy_analyze
status = runtime.install(host.ToolAgent, fraction=0.25)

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
obj._python_modules = {}

class BoundStep:
    def __init__(self, session):
        self.__self__ = session

    def __call__(self):
        return {}

session = SimpleNamespace(
    started_at=time.monotonic() - 30.0,
    solver=SimpleNamespace(max_runtime_s_per_game=100.0),
)
step_env = BoundStep(session)

state = SimpleNamespace(
    current_frame=SimpleNamespace(
        ascii="WWW\nWBW\nWWW",
        step=1,
        level=1,
    )
)
first = obj.analyze(
    "state.json",
    1,
    valid_actions=["ACTION1", "ACTION2"],
    step_env=step_env,
    runtime_state_source=lambda: state,
)
second = obj.analyze(
    "state.json",
    2,
    valid_actions=["ACTION1", "ACTION2"],
    step_env=step_env,
    runtime_state_source=lambda: state,
)
state.current_frame.level = 2
level_reset = obj.analyze(
    "state.json",
    3,
    valid_actions=["ACTION1", "ACTION2"],
    step_env=step_env,
    runtime_state_source=lambda: state,
)
missing = runtime.audit_due(
    obj,
    None,
    lambda: state,
    fraction=0.25,
)
payload = {
    "status": status,
    "first_prompt": first,
    "second_prompt": second,
    "level_reset_prompt": level_reset,
    "missing": missing,
    "first_injected": runtime.STRATEGY_AUDIT_PROMPT in first,
    "second_not_injected": runtime.STRATEGY_AUDIT_PROMPT not in second,
    "level_reset_not_injected": runtime.STRATEGY_AUDIT_PROMPT not in level_reset,
    "base_prompt_preserved": "Valid actions right now:" in first,
    "missing_fail_open": missing == (False, "host_unavailable"),
}
print(json.dumps(payload, sort_keys=True))
'''
    code = code.replace("__MODULE_SOURCE__", repr(module_source))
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
            "AGI Boys strategy-audit host runtime failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    payload = json.loads(
        [line for line in completed.stdout.splitlines() if line.strip()][-1]
    )
    payload["checks"] = {
        "installed": payload["status"].get("installed") is True,
        "fraction_exact": payload["status"].get("fraction") == 0.25,
        "first_injected": payload["first_injected"] is True,
        "second_not_injected": payload["second_not_injected"] is True,
        "level_reset_not_injected": (
            payload["level_reset_not_injected"] is True
        ),
        "base_prompt_preserved": payload["base_prompt_preserved"] is True,
        "missing_fail_open": payload["missing_fail_open"] is True,
    }
    payload["module_sha256"] = __import__("hashlib").sha256(
        MODULE_PATH.read_bytes()
    ).hexdigest()
    payload["ok"] = all(payload["checks"].values())
    payload["claim_boundary"] = (
        "Actual AGI Boys ToolAgent prompt host with a synthetic clock. "
        "This proves trigger and fail-open wiring, not a game-score gain."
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
