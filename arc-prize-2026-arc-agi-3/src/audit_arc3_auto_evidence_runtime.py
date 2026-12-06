"""Exercise H86 automatic effect evidence in the real ToolAgent host."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_toolkit_auto_evidence_candidate import (
    extended_runtime_source,
    runtime_sha256,
    tools_sha256,
)
from src.build_arc3_adaptive_toolkit_effect_table_candidate import (
    extended_tools_source,
)


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_AUTO_EVIDENCE_RUNTIME_20261030.json"


def run_checks() -> dict[str, Any]:
    tools_source = extended_tools_source()
    runtime_source = extended_runtime_source()
    environment = dict(os.environ)
    environment.update(
        {
            "ARC3_SYSTEM_PROMPT_PREFIX": (
                "Competition scoring and pacing:\n"
                "Test prefix for the auto-evidence runtime check.\n"
            ),
            "PYTHONPATH": os.pathsep.join(
                filter(
                    None,
                    [
                        str(HARNESS_ROOT),
                        str(ROOT),
                        environment.get("PYTHONPATH", ""),
                    ],
                )
            ),
        }
    )
    code = r'''
import json
import types
from types import SimpleNamespace

tools_source = __TOOLS_SOURCE__
runtime_source = __RUNTIME_SOURCE__
runtime = types.ModuleType("arc3_auto_evidence_runtime_check")
exec(compile(runtime_source, "<auto-evidence-runtime>", "exec"), runtime.__dict__)

import inference.agent.tool_agent as agent

base_prompt = (
    "The code executed 1 action. Current state: step 2, level 1. "
    "Valid actions right now: UP, DOWN, LEFT, RIGHT.\n"
    "Only tool: `python`."
)

def fake_user_prompt(self, action_num, **kwargs):
    return base_prompt

agent.ToolAgent._build_user_prompt = fake_user_prompt
status = runtime.install(tools_source)

def frame(text, step, level=1):
    return SimpleNamespace(ascii=text, step=step, level=level)

same = "WWW\nWBW\nWWW"
changed = "WRW\nWBW\nWWW"
history = [
    SimpleNamespace(frame=frame(same, 1), action="", result={}),
    SimpleNamespace(frame=frame(same, 2), action="UP", result={}),
]
obj = agent.ToolAgent.__new__(agent.ToolAgent)
repeat_prompt = obj._build_user_prompt(
    1,
    valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
    current_frame=frame(same, 2),
    history_entries=history,
    previous_step_summary={},
)
novel_prompt = obj._build_user_prompt(
    1,
    valid_actions=["UP", "DOWN", "LEFT", "RIGHT"],
    current_frame=frame(changed, 2),
    history_entries=history,
    previous_step_summary={},
)
rendered_system = agent._build_system_prompt(tool_output_tokens=3072)
payload = {
    "status": status,
    "repeat_prompt": repeat_prompt,
    "novel_prompt": novel_prompt,
    "repeat_has_evidence": "Exact visible-state action evidence" in repeat_prompt,
    "repeat_effect_exact": "UP=noopx1" in repeat_prompt,
    "repeat_untried_exact": "DOWN, LEFT, RIGHT" in repeat_prompt,
    "novel_has_evidence": "Exact visible-state action evidence" in novel_prompt,
    "system_guidance_present": (
        "the user message automatically includes its observed action effects" in rendered_system
    ),
    "scoring_prefix_present": (
        "Competition scoring and pacing:\nTest prefix" in rendered_system
    ),
    "rendered_system_chars": len(rendered_system),
}
print(json.dumps(payload, sort_keys=True))
'''
    code = code.replace("__TOOLS_SOURCE__", repr(tools_source))
    code = code.replace("__RUNTIME_SOURCE__", repr(runtime_source))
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
            "auto evidence runtime check failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    payload = json.loads(lines[-1])
    payload["checks"] = {
        "installed": payload["status"].get("installed") is True,
        "repeat_injected": payload["repeat_has_evidence"] is True,
        "repeat_effect_exact": payload["repeat_effect_exact"] is True,
        "repeat_untried_exact": payload["repeat_untried_exact"] is True,
        "novel_not_injected": payload["novel_has_evidence"] is False,
        "system_guidance_present": payload["system_guidance_present"] is True,
        "scoring_prefix_preserved": payload["scoring_prefix_present"] is True,
    }
    payload["tools_source_sha256"] = tools_sha256()
    payload["runtime_source_sha256"] = runtime_sha256()
    payload["ok"] = all(payload["checks"].values())
    payload["claim_boundary"] = (
        "Real ToolAgent user-prompt rendering with synthetic history only. No "
        "model, game, or score is evaluated."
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
