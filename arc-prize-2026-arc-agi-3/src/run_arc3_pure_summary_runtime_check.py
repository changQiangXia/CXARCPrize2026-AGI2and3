"""Apply the pure summary patches to a temp harness and exercise summaries."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from src.build_arc3_adaptive_floor_handoff_current_candidate import (
    MESSAGE_ANCHOR,
    NORMALIZER_SOURCE,
    TOOL_AGENT_ANCHOR,
)
from src.build_arc3_adaptive_floor_length_nudge_candidate import (
    PATCH_AFTER as LENGTH_AFTER,
    PATCH_BEFORE as LENGTH_BEFORE,
)
from src.build_arc3_adaptive_floor_structured_summary_candidate import (
    HANDOFF_SUMMARY_PROMPT_PREFIX,
    PATCH_AFTER as SUMMARY_AFTER,
    PATCH_BEFORE as SUMMARY_BEFORE,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"


def _replace_once(text: str, before: str, after: str, label: str) -> str:
    if text.count(before) != 1:
        raise RuntimeError(
            f"{label} marker count is {text.count(before)}, expected one"
        )
    return text.replace(before, after, 1)


def _patched_tool_agent_text() -> str:
    path = SOURCE_ROOT / "inference/agent/tool_agent.py"
    text = path.read_text(encoding="utf-8")
    text = _replace_once(
        text,
        LENGTH_BEFORE,
        LENGTH_AFTER,
        "length nudge",
    )
    text = _replace_once(
        text,
        SUMMARY_BEFORE,
        SUMMARY_AFTER,
        "structured summary",
    )
    text = _replace_once(
        text,
        MESSAGE_ANCHOR,
        NORMALIZER_SOURCE + "\n\n\n" + MESSAGE_ANCHOR,
        "current normalizer helper",
    )
    after_text = (
        '        text = _normalize_message_content('
        'message.get("content", "")).strip()\n'
        "        text = _arc3_normalize_summary_current(\n"
        "            text, self._last_step_summary\n"
        "        )\n"
        '        if message.get("tool_calls"):\n'
    )
    return _replace_once(
        text,
        TOOL_AGENT_ANCHOR,
        after_text,
        "current normalizer call",
    )


def run_policy(
    *,
    replace_history: bool,
    summary_max_gen: int = 12_288,
    summary_interval: int = 8_192,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as temporary:
        temp_root = Path(temporary)
        package_root = temp_root / "ARC3-Inference"
        shutil.copytree(
            SOURCE_ROOT,
            package_root,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        patched_path = (
            package_root / "inference/agent/tool_agent.py"
        )
        patched_path.write_text(
            _patched_tool_agent_text(),
            encoding="utf-8",
        )
        environment = dict(os.environ)
        environment.update(
            {
                "ARC3_SUMMARY_INTERVAL_TOKENS": str(summary_interval),
                "ARC3_SUMMARY_TURN_CONTEXT": "0",
                "ARC3_DRAIN_STOP_AT_SUMMARIES": "1",
                "ARC3_SUMMARY_REPLACES_HISTORY": (
                    "1" if replace_history else "0"
                ),
                "ARC3_SUMMARY_ENABLE_THINKING": "0",
                "ARC3_SUMMARY_MAX_GEN": str(summary_max_gen),
                "ARC3_SUMMARY_PROMPT_PREFIX": (
                    HANDOFF_SUMMARY_PROMPT_PREFIX
                ),
                "PYTHONPATH": os.pathsep.join(
                    filter(
                        None,
                        [
                            str(package_root),
                            environment.get("PYTHONPATH", ""),
                        ],
                    )
                ),
            }
        )
        code = r"""
from inference.agent import tool_agent as t

agent = object.__new__(t.ToolAgent)
agent._history_messages = [
    {"role": "user", "content": "old question"},
    {"role": "assistant", "content": "old response"},
]
agent._summary_context_tokens_since_attempt = __SUMMARY_INTERVAL__
agent._system_prompt = "system"
agent._max_output_tokens = 12288
agent._last_step_summary = {
    "level": 8,
    "end_action_num": 142,
    "executed_count": 1,
    "gameplay_changed": True,
    "executed_actions": ["LEFT"],
}
agent._accumulate_usage_tokens = lambda *args, **kwargs: None
agent._note_history_evicted = lambda: None

summary = (
    "CURRENT: Level 8, progress completed; red gate remains open.\n"
    "VERIFIED: key opened the red gate.\n"
    "REFUTED: none observed.\n"
    "OPEN: lower switch.\n"
    "PLAN: probe the lower switch.\n"
    "BUDGET: 20 actions remain.\n"
    "LIMITS: observation separated from assumption.\n"
) + ("evidence " * 800)

class Result:
    usage = {"completion_tokens": 100}
    finish_reason = "stop"
    message = {"content": summary, "tool_calls": []}

captured = {}
def complete(messages, **kwargs):
    captured["request"] = messages[-1]["content"]
    return Result()

agent._chat_completion = complete
events = []
agent._maybe_append_rolling_summary(
    lambda kind, text: events.append((kind, text)),
    [],
)
reply_index = 1 if t._summary_replaces_history() else -1
reply = agent._history_messages[reply_index]["content"]
assert "step 142" in reply
assert "status=SAME_LEVEL" in reply
assert "progress completed" not in reply.lower()
assert "red gate remains open" in reply
assert "CURRENT:" in captured["request"]
assert "VERIFIED:" in captured["request"]
assert events[-1][0] == "ROLLING SUMMARY"
print(len(agent._history_messages), len(reply))
"""
        code = code.replace("__SUMMARY_INTERVAL__", str(summary_interval))
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(
                "runtime summary check failed: "
                f"stdout={result.stdout}\nstderr={result.stderr}"
            )
        parts = result.stdout.strip().splitlines()
        history_count, reply_chars = (
            int(parts[-1].split()[0]),
            int(parts[-1].split()[1]),
        )
        expected_history_count = 2 if replace_history else 4
        if history_count != expected_history_count:
            raise RuntimeError(
                f"history count {history_count} != {expected_history_count}"
            )
        return {
            "replace_history": replace_history,
            "summary_max_gen": summary_max_gen,
            "summary_interval": summary_interval,
            "history_messages": history_count,
            "summary_chars": reply_chars,
            "ok": True,
        }


def run_checks() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "claim_boundary": (
            "Temporary patched-harness fake-agent test only. It validates "
            "summary replacement/compaction and CURRENT repair behavior, not "
            "full-game quality."
        ),
        "replacement": run_policy(replace_history=True),
        "compaction": run_policy(replace_history=False),
        "bounded_replacement": run_policy(
            replace_history=True,
            summary_max_gen=4_096,
        ),
        "balanced_replacement": run_policy(
            replace_history=True,
            summary_max_gen=4_096,
            summary_interval=12_288,
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "research" / "ARC3_PURE_SUMMARY_RUNTIME_CHECK.json",
    )
    args = parser.parse_args()
    report = run_checks()
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
