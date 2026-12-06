"""Exercise H84 click guard through the real sandboxed Python tool."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_toolkit_candidate import _public_sources
from src.build_arc3_adaptive_toolkit_click_guard_candidate import (
    patched_runtime_sha256,
    patched_runtime_source,
)


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_CLICK_GUARD_RUNTIME_20261030.json"


def run_checks() -> dict[str, Any]:
    tools_source, _ = _public_sources()
    runtime_source = patched_runtime_source()
    environment = dict(os.environ)
    environment.update(
        {
            "ARC3_SYSTEM_PROMPT_PREFIX": (
                "Competition scoring and pacing:\n"
                "Test prefix for the click guard runtime check.\n"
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

tools_source = __TOOLS_SOURCE__
runtime_source = __RUNTIME_SOURCE__
runtime = types.ModuleType("arc3_click_guard_runtime_check")
exec(compile(runtime_source, "<click-runtime>", "exec"), runtime.__dict__)
status = runtime.install(tools_source)

import inference.agent.python_tool_sandbox as sandbox
import inference.agent.tool_agent as agent

calls = []

def handler(actions, **kwargs):
    calls.append(list(actions))
    return {
        "action_result": {
            "executed": True,
            "action_num": len(calls),
            "action_display": "MOUSE(row=1, col=2)",
            "done": False,
            "level_completed": False,
            "game_over": False,
            "run_complete": False,
            "board_changed": True,
        },
        "state": {},
    }

loop_code = """
for i in range(11):
    print(action([{"action": "MOUSE", "row": 1, "col": 2}]))
"""
loop_result = sandbox.run_sandboxed_python(
    code=loop_code,
    timeout_seconds=10,
    initial_state={},
    action_handler=handler,
)
loop_calls = len(calls)

single_code = """
for i in range(10):
    action([{"action": "MOUSE", "row": 3, "col": 4}])
"""
first = sandbox.run_sandboxed_python(
    code=single_code,
    timeout_seconds=10,
    initial_state={},
    action_handler=handler,
)
before_second = len(calls)
second = sandbox.run_sandboxed_python(
    code='action([{"action": "MOUSE", "row": 3, "col": 4}])',
    timeout_seconds=10,
    initial_state={},
    action_handler=handler,
)
second_calls = len(calls) - before_second

before_batch = len(calls)
batch_code = """
action([
    {"action": "MOUSE", "row": 5, "col": 6},
    {"action": "MOUSE", "row": 5, "col": 6},
    {"action": "MOUSE", "row": 5, "col": 6},
    {"action": "MOUSE", "row": 5, "col": 6},
    {"action": "MOUSE", "row": 5, "col": 6},
    {"action": "MOUSE", "row": 5, "col": 6},
    {"action": "MOUSE", "row": 5, "col": 6},
    {"action": "MOUSE", "row": 5, "col": 6},
    {"action": "MOUSE", "row": 5, "col": 6},
    {"action": "MOUSE", "row": 5, "col": 6},
    {"action": "MOUSE", "row": 5, "col": 6},
])
"""
batch = sandbox.run_sandboxed_python(
    code=batch_code,
    timeout_seconds=10,
    initial_state={},
    action_handler=handler,
)
batch_calls = len(calls) - before_batch

rendered = agent._build_system_prompt(tool_output_tokens=3072)
payload = {
    "install_status": status,
    "loop_host_calls": loop_calls,
    "loop_error": loop_result.get("error", ""),
    "loop_action_results": len(loop_result.get("action_results") or []),
    "ten_then_one_host_calls": second_calls,
    "ten_then_one_error": second.get("error", ""),
    "oversize_batch_host_calls": batch_calls,
    "oversize_batch_error": batch.get("error", ""),
    "guidance_present": "Repeated click-coordinate guard" in rendered,
    "scoring_prefix_present": (
        "Competition scoring and pacing:\nTest prefix" in rendered
    ),
    "rendered_chars": len(rendered),
    "bootstrap_guard_present": "_guarded_click_action" in sandbox._SANDBOX_BOOTSTRAP,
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
            "click guard runtime check failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    payload = json.loads(lines[-1])
    payload["checks"] = {
        "installed": payload["install_status"].get("installed") is True,
        "eleven_loop_stops_after_ten": (
            payload["loop_host_calls"] == 10
            and payload["loop_action_results"] == 10
            and "already executed 10 times" in payload["loop_error"]
        ),
        "next_snippet_clears_counts": (
            payload["ten_then_one_host_calls"] == 1
        ),
        "oversize_batch_rejected_before_action": (
            payload["oversize_batch_host_calls"] == 0
            and "already executed 10 times"
            in payload["oversize_batch_error"]
        ),
        "prompt_guidance_present": payload["guidance_present"] is True,
        "scoring_prefix_preserved": payload["scoring_prefix_present"] is True,
        "bootstrap_guard_present": payload["bootstrap_guard_present"] is True,
    }
    payload["runtime_patch_sha256"] = patched_runtime_sha256()
    payload["ok"] = all(payload["checks"].values())
    payload["claim_boundary"] = (
        "Real sandbox transport behavior with a fake action host only. No game "
        "or model score is evaluated."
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
