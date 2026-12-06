"""Exercise H85 effect_table through the real sandboxed Python tool."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_toolkit_effect_table_candidate import (
    extended_runtime_sha256,
    extended_runtime_source,
    extended_tools_sha256,
    extended_tools_source,
)


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_EFFECT_TABLE_RUNTIME_20261030.json"


def run_checks() -> dict[str, Any]:
    tools_source = extended_tools_source()
    runtime_source = extended_runtime_source()
    environment = dict(os.environ)
    environment.update(
        {
            "ARC3_SYSTEM_PROMPT_PREFIX": (
                "Competition scoring and pacing:\n"
                "Test prefix for the effect-table runtime check.\n"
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
import copy
import json
import types

tools_source = __TOOLS_SOURCE__
runtime_source = __RUNTIME_SOURCE__
runtime = types.ModuleType("arc3_effect_table_runtime_check")
exec(compile(runtime_source, "<effect-runtime>", "exec"), runtime.__dict__)
status = runtime.install(tools_source)

import inference.agent.python_tool_sandbox as sandbox
import inference.agent.tool_agent as agent

def frame(text, step, level=1):
    rows = text.splitlines()
    return {
        "ascii": text,
        "step": step,
        "level": level,
        "shape": [len(rows), len(rows[0])],
        "grid": [[ord(ch) for ch in row] for row in rows],
    }

same = "WWW\nWBW\nWWW"
changed = "WRW\nWBW\nWWW"
history = [
    {"frame": frame(same, 1), "action": "", "result": {}, "last_action_result": {}},
    {"frame": frame(same, 2), "action": "UP", "result": {}, "last_action_result": {}},
    {"frame": frame(changed, 3), "action": "RIGHT", "result": {}, "last_action_result": {}},
]
base_state = {
    "current_frame": frame(same, 2),
    "history": history[:2],
    "valid_actions": ["UP", "DOWN", "LEFT", "RIGHT", "SPACE"],
    "last_action_call_result": {},
    "last_action_result": {},
    "death_ledger": {"attempts": []},
}
repeat = sandbox.run_sandboxed_python(
    code="result = effect_table()",
    timeout_seconds=10,
    initial_state=copy.deepcopy(base_state),
    action_handler=lambda actions, **kwargs: (_ for _ in ()).throw(
        RuntimeError("effect_table must not act")
    ),
)

novel_state = copy.deepcopy(base_state)
novel_state["current_frame"] = frame(changed, 3)
novel_state["history"] = history
novel = sandbox.run_sandboxed_python(
    code="result = effect_table()",
    timeout_seconds=10,
    initial_state=novel_state,
    action_handler=lambda actions, **kwargs: (_ for _ in ()).throw(
        RuntimeError("effect_table must not act")
    ),
)

rendered = agent._build_system_prompt(tool_output_tokens=3072)
payload = {
    "install_status": status,
    "repeat_result": repeat.get("result"),
    "repeat_error": repeat.get("error", ""),
    "novel_result": novel.get("result"),
    "novel_error": novel.get("error", ""),
    "guidance_present": "Before choosing a long plan from a repeated visible state" in rendered,
    "scoring_prefix_present": (
        "Competition scoring and pacing:\nTest prefix" in rendered
    ),
    "bootstrap_helper_present": "def effect_table(" in sandbox._SANDBOX_BOOTSTRAP,
    "rendered_chars": len(rendered),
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
            "effect table runtime check failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    payload = json.loads(lines[-1])
    repeat = payload["repeat_result"] or {}
    novel = payload["novel_result"] or {}
    payload["checks"] = {
        "installed": payload["install_status"].get("installed") is True,
        "repeat_detected": repeat.get("status") == "repeat",
        "repeat_action_effect_exact": repeat.get("observed_actions")
        == {"UP": {"count": 1, "effects": ["noop"]}},
        "repeat_untried_exact": repeat.get("untried_valid_actions")
        == ["DOWN", "LEFT", "RIGHT", "SPACE"],
        "novel_detected": novel.get("status") == "novel",
        "no_runtime_error": (
            not payload["repeat_error"]
            and not payload["novel_error"]
        ),
        "prompt_guidance_present": payload["guidance_present"] is True,
        "scoring_prefix_preserved": payload["scoring_prefix_present"] is True,
        "bootstrap_helper_present": payload["bootstrap_helper_present"] is True,
    }
    payload["tools_source_sha256"] = extended_tools_sha256()
    payload["runtime_source_sha256"] = extended_runtime_sha256()
    payload["ok"] = all(payload["checks"].values())
    payload["claim_boundary"] = (
        "Real sandbox helper behavior with synthetic frame history only. No "
        "game or model score is evaluated."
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
