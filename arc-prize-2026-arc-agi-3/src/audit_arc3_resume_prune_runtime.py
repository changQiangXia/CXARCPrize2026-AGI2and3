"""Audit the real ARC3 harness control-context pruning switch."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
HARNESS_ROOT = (
    ROOT
    / "research"
    / "work"
    / "the_agi_boys_patched"
    / "ARC3-Inference"
)
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_RESUME_PRUNE_RUNTIME.json"


def run_checks() -> dict[str, Any]:
    code = r'''
import json
import os
from pathlib import Path
import inference.agent.tool_agent as host

messages = [
    {"role": "system", "content": "system"},
    {
        "role": "user",
        "content": [
            {"type": "text", "text": "resume restatement"},
            {
                "type": "image_url",
                "image_url": {"url": "data:image/png;base64,AAAA"},
            },
        ],
        "_arc3_control": "resume",
    },
    {
        "role": "assistant",
        "reasoning_content": "durable reasoning",
        "tool_calls": [{"id": "call-1"}],
    },
    {
        "role": "tool",
        "tool_call_id": "call-1",
        "content": "durable tool result",
    },
]

os.environ["ARC3_PRUNE_CONTROL_CONTEXT"] = "0"
os.environ["ARC3_PRUNE_NUDGES"] = "0"
os.environ["ARC3_PRUNE_RESUME_PROMPTS"] = "0"
os.environ["ARC3_PRUNE_DEAD_STUBS"] = "0"
original = host._prune_control_messages(messages)
disabled_switch = not host._any_control_pruning_enabled()
os.environ["ARC3_PRUNE_CONTROL_CONTEXT"] = "1"
pruned = host._prune_control_messages(messages)

def tool_integrity(items):
    call_ids = set()
    orphans = 0
    for item in items:
        role = str(item.get("role") or "")
        if role == "assistant":
            for call in item.get("tool_calls") or []:
                if isinstance(call, dict) and call.get("id"):
                    call_ids.add(str(call["id"]))
        elif role == "tool":
            call_id = str(item.get("tool_call_id") or "")
            if not call_id or call_id not in call_ids:
                orphans += 1
    return orphans

run_dir = Path(__RUN_DIR__)
log_requests = 0
log_controls_removed = 0
log_trailing_users_removed = 0
log_unexpected_noncontrol_loss = 0
log_orphan_tools_after = 0
for path in sorted(run_dir.glob("*_p0_requests.jsonl")):
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("event") != "request":
                continue
            log_requests += 1
            original = list(row.get("messages") or [])
            actual_pruned = host._prune_control_messages(original)
            controls = [
                item for item in original
                if "_arc3_control" in item
            ]
            expected = [
                item for item in original
                if "_arc3_control" not in item
            ]
            while (
                expected
                and str(expected[-1].get("role") or "") == "user"
            ):
                expected.pop()
            log_controls_removed += len(controls)
            log_trailing_users_removed += (
                len(original) - len(controls) - len(expected)
            )
            if actual_pruned != expected:
                log_unexpected_noncontrol_loss += 1
            log_orphan_tools_after += tool_integrity(actual_pruned)

print(json.dumps({
    "disabled_switch": disabled_switch,
    "enabled_count": len(pruned),
    "removed_control": all(
        "_arc3_control" not in message for message in pruned
    ),
    "assistant_preserved": any(
        message.get("role") == "assistant"
        and message.get("reasoning_content") == "durable reasoning"
        for message in pruned
    ),
    "tool_result_preserved": any(
        message.get("role") == "tool"
        and message.get("content") == "durable tool result"
        for message in pruned
    ),
    "system_preserved": (
        pruned
        and pruned[0].get("role") == "system"
    ),
    "log_requests": log_requests,
    "log_controls_removed": log_controls_removed,
    "log_trailing_users_removed": log_trailing_users_removed,
    "log_unexpected_noncontrol_loss": (
        log_unexpected_noncontrol_loss
    ),
    "log_orphan_tools_after": log_orphan_tools_after,
}, sort_keys=True))
'''
    code = code.replace(
        "__RUN_DIR__",
        repr(
            str(
                ROOT
                / "remote_outputs"
                / "arc3_safe_arbiter_dev_v3_complete"
            )
        ),
    )
    environment = dict(os.environ)
    environment["PYTHONPATH"] = os.pathsep.join(
        [str(HARNESS_ROOT), str(ROOT), environment.get("PYTHONPATH", "")]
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
            "resume-prune runtime failed: "
            f"stdout={completed.stdout}\nstderr={completed.stderr}"
        )
    payload = json.loads(
        [line for line in completed.stdout.splitlines() if line.strip()][-1]
    )
    checks = {
        "disabled_switch": payload["disabled_switch"] is True,
        "enabled_removes_one": payload["enabled_count"] == 3,
        "control_removed": payload["removed_control"] is True,
        "assistant_preserved": payload["assistant_preserved"] is True,
        "tool_result_preserved": (
            payload["tool_result_preserved"] is True
        ),
        "system_preserved": payload["system_preserved"] is True,
        "log_requests_exact": payload["log_requests"] == 258,
        "log_controls_removed_exact": (
            payload["log_controls_removed"] == 1402
        ),
        "log_unexpected_noncontrol_loss_zero": (
            payload["log_unexpected_noncontrol_loss"] == 0
        ),
        "log_orphan_tools_zero": (
            payload["log_orphan_tools_after"] == 0
        ),
    }
    return {
        "schema_version": 1,
        "checks": checks,
        "log_diagnostics": {
            "requests": payload["log_requests"],
            "control_messages_removed": payload[
                "log_controls_removed"
            ],
            "trailing_user_openers_removed": payload[
                "log_trailing_users_removed"
            ],
            "unexpected_noncontrol_loss_requests": payload[
                "log_unexpected_noncontrol_loss"
            ],
            "orphan_tool_messages_after": payload[
                "log_orphan_tools_after"
            ],
        },
        "failed": [
            name for name, passed in checks.items() if not passed
        ],
        "ok": all(checks.values()),
        "claim_boundary": (
            "The exact ARC3 harness removes tagged control messages and "
            "trailing user openers used for alternation repair. Every removed "
            "non-control message is an expected trailing opener; assistant "
            "calls, tool results, and earlier user messages are preserved."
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
