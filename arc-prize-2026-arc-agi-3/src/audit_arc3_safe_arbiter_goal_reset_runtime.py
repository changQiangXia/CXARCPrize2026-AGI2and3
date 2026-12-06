"""Audit safe-arbiter and long-stall goal-reset wrappers together."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from src.build_arc3_agi_boys_tree_effect_prior_candidate import (
    SYSTEM_BRIDGE_SOURCE,
)
from src.build_arc3_agi_boys_tree_effect_safe_arbiter_candidate import (
    build_module_source as build_tree_module_source,
)


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = (
    ROOT
    / "research"
    / "work"
    / "the_agi_boys_patched"
    / "ARC3-Inference"
)
STATE_EVIDENCE_SOURCE = ROOT / "src" / "arc3_state_evidence.py"
HYPOTHESIS_PROBE_SOURCE = ROOT / "src" / "arc3_hypothesis_probe.py"
DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_SAFE_ARBITER_GOAL_RESET_RUNTIME.json"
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
import sys
import types
from pathlib import Path
from types import SimpleNamespace

tree_source = __TREE_SOURCE__
state_source = __STATE_SOURCE__
probe_source = __PROBE_SOURCE__
bridge_source = __BRIDGE_SOURCE__
probe_status_dir = Path(__PROBE_STATUS_DIR__)

tree_runtime = types.ModuleType("arc3_tree_direction_advisor")
sys.modules["arc3_tree_direction_advisor"] = tree_runtime
exec(compile(tree_source, "<tree-module>", "exec"), tree_runtime.__dict__)

state_runtime = types.ModuleType("arc3_state_evidence")
sys.modules["arc3_state_evidence"] = state_runtime
exec(compile(state_source, "<state-evidence>", "exec"), state_runtime.__dict__)

probe_runtime = types.ModuleType("arc3_hypothesis_probe")
sys.modules["arc3_hypothesis_probe"] = probe_runtime
exec(compile(probe_source, "<hypothesis-probe>", "exec"), probe_runtime.__dict__)

def fake_load(self):
    self._status["loaded"] = True
    return True

def fake_predict(self, rows):
    return [0.1, 0.3, 0.5, 0.1][:len(rows)]

tree_runtime.TreeDirectionAdvisor._load = fake_load
tree_runtime.TreeDirectionAdvisor._predict = fake_predict

import inference.agent.tool_agent as host

def frame(text, step, level):
    return SimpleNamespace(ascii=text, step=step, level=level)

same = "W" * 64 + "\n" + ("W" + "B" * 62 + "W\n") * 62 + "W" * 64
current_state_action_num = 1

def fake_load_runtime_state(state_path):
    del state_path
    current = frame(same, current_state_action_num, 1)
    history = [
        SimpleNamespace(
            action="RIGHT",
            frame=frame(same, action_num, 1),
        )
        for action_num in range(1, current_state_action_num + 1)
    ]
    return current, history

host.load_runtime_state = fake_load_runtime_state

def fake_analyze(
    self,
    state_path,
    action_num,
    valid_actions=None,
    step_env=None,
    **kwargs,
):
    del state_path, step_env, kwargs
    prompt = self._build_user_prompt(
        action_num,
        valid_actions=valid_actions,
        current_frame=frame(same, action_num, 1),
        history_entries=[],
        previous_step_summary=self._last_step_summary,
    )
    return SimpleNamespace(prompt=prompt)

host.ToolAgent.analyze = fake_analyze
tree_status = tree_runtime.install(
    "unused-model-path",
    max_calls_per_game=6,
    max_calls_per_level=2,
    min_interval_seconds=0,
    min_margin=0.04,
    skip_mouse_repeat=True,
    prefer_non_space_second=True,
)
exec(
    compile(bridge_source, "<system-bridge>", "exec"),
    {
        "_sys_functools": functools,
        "_sys_re": re,
        "_sys_agent": host,
    },
)
arbiter_status = tree_runtime.install_safe_arbiter(host)

probe_status = probe_runtime.install_hypothesis_probe(
    host.ToolAgent,
    config=probe_runtime.ProbeConfig(
        enabled=True,
        no_progress_actions=120,
        repeat_actions=180,
        max_probes_per_level=2,
        adaptive_schedule_enabled=True,
        adaptive_early_actions=60,
        adaptive_window=32,
        adaptive_max_entropy=0.45,
        adaptive_min_bigram_repeat=0.70,
        context_drain_enabled=False,
        new_level_enabled=False,
        evidence_enabled=True,
        action_effects_enabled=True,
        probe_feedback_enabled=True,
    ),
    strict=True,
    status_dir=probe_status_dir,
    frame_loader=host.load_runtime_state,
)

agent = host.ToolAgent()
valid = ["ACTION1", "ACTION2", "ACTION3", "ACTION4"]
agent._last_step_summary = {
    "end_action_num": 1,
    "level": 1,
    "executed_actions": ["UP"],
    "executed_count": 1,
}
first = agent.analyze(Path("/tmp/state-a"), 1, valid_actions=valid)
current_state_action_num = 60
agent._last_step_summary = {
    "end_action_num": 60,
    "level": 1,
    "executed_actions": ["UP"],
    "executed_count": 1,
    "board_changed": False,
}
second = agent.analyze(Path("/tmp/state-a"), 60, valid_actions=valid)
controller = agent._hip_controller

blocked = False
try:
    agent._normalize_python_actions(["UP", "DOWN"])
except Exception as exc:
    blocked = exc.__class__.__name__ == "ProbeConstraintError"

status_path = probe_status_dir / "state-a.json"
print(json.dumps({
    "tree_status": tree_status,
    "arbiter_status": arbiter_status,
    "probe_status": probe_status,
    "first_prompt_has_reset": "DECISION RESET" in first.prompt,
    "second_prompt_has_reset": "DECISION RESET" in second.prompt,
    "second_prompt": second.prompt[-7000:],
    "trigger_reason": controller.status.last_reason,
    "triggers": controller.status.triggers,
    "no_progress_triggers": controller.status.no_progress_triggers,
    "actions_remaining": controller.actions_remaining,
    "threshold_source": controller.last_no_progress_threshold_source,
    "batch_blocked": blocked,
    "status_exists": status_path.is_file(),
}, sort_keys=True))
'''
    with tempfile.TemporaryDirectory(
        prefix="arc3-goal-reset-audit-"
    ) as temporary_directory:
        temporary_root = Path(temporary_directory)
        script_path = temporary_root / "runtime_audit_bootstrap.py"
        probe_status_dir = temporary_root / "probe-metrics"
        code = (
            code.replace(
                "__TREE_SOURCE__",
                repr(
                    build_tree_module_source().split("\n", 1)[1]
                ),
            )
            .replace(
                "__STATE_SOURCE__",
                repr(STATE_EVIDENCE_SOURCE.read_text(encoding="utf-8")),
            )
            .replace(
                "__PROBE_SOURCE__",
                repr(HYPOTHESIS_PROBE_SOURCE.read_text(encoding="utf-8")),
            )
            .replace(
                "__BRIDGE_SOURCE__",
                repr(SYSTEM_BRIDGE_SOURCE),
            )
            .replace(
                "__PROBE_STATUS_DIR__",
                repr(str(probe_status_dir)),
            )
        )
        script_path.write_text(code, encoding="utf-8")
        completed = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    if completed.returncode:
        raise RuntimeError(
            "goal-reset runtime failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    payload = json.loads(
        [line for line in completed.stdout.splitlines() if line.strip()][-1]
    )
    payload["checks"] = {
        "tree_installed": payload["tree_status"].get("installed") is True,
        "arbiter_installed": (
            payload["arbiter_status"].get("installed") is True
        ),
        "probe_installed": (
            payload["probe_status"].get("installed") is True
        ),
        "first_turn_not_reset": (
            payload["first_prompt_has_reset"] is False
        ),
        "second_turn_reset": payload["second_prompt_has_reset"] is True,
        "trigger_reason_exact": payload["trigger_reason"] == "no_progress",
        "adaptive_early_exact": (
            payload["threshold_source"] == "adaptive_early"
        ),
        "trigger_count_exact": payload["triggers"] == 1,
        "no_progress_count_exact": (
            payload["no_progress_triggers"] == 1
        ),
        "one_action_remaining": payload["actions_remaining"] == 1,
        "batch_blocked": payload["batch_blocked"] is True,
        "status_exists": payload["status_exists"] is True,
    }
    payload["ok"] = all(payload["checks"].values())
    payload["claim_boundary"] = (
        "Actual ToolAgent wrappers with a mocked analyzer. It verifies "
        "trigger integration and one-action enforcement, not model benefit."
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
