"""Tests for the rolling semantic-compaction candidate."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

from src.validate_arc3_adaptive_floor_semantic_compaction_candidate import (
    validate,
)


ROOT = Path(__file__).resolve().parents[1]
TOOL_AGENT_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"


class AdaptiveFloorSemanticCompactionCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(
            report["confirmed_delta_vs_dead_reasoning"],
            0.0,
        )

    def test_harness_reads_summary_switches_at_runtime(self) -> None:
        environment = dict(os.environ)
        environment.update(
            {
                "ARC3_SUMMARY_INTERVAL_TOKENS": "8192",
                "ARC3_SUMMARY_TURN_CONTEXT": "1",
                "ARC3_DRAIN_STOP_AT_SUMMARIES": "1",
                "ARC3_SUMMARY_REPLACES_HISTORY": "0",
                "ARC3_SUMMARY_ENABLE_THINKING": "0",
                "ARC3_SUMMARY_MAX_GEN": "12288",
            }
        )
        environment["PYTHONPATH"] = os.pathsep.join(
            filter(
                None,
                [
                    str(TOOL_AGENT_ROOT),
                    environment.get("PYTHONPATH", ""),
                ],
            )
        )
        code = (
            "from inference.agent import tool_agent as t; "
            "assert t._summary_interval_tokens() == 8192; "
            "assert t._summary_turn_context() is True; "
            "assert t._drain_stop_at_summaries() is True; "
            "assert t._summary_replaces_history() is False; "
            "assert t._summary_enable_thinking() is False; "
            "assert t._summary_max_gen_tokens(12288) == 12288"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"stdout={result.stdout}\nstderr={result.stderr}",
        )

    def test_embedded_harness_appends_summary_without_replacing_history(
        self,
    ) -> None:
        environment = dict(os.environ)
        environment.update(
            {
                "ARC3_SUMMARY_INTERVAL_TOKENS": "8192",
                "ARC3_SUMMARY_TURN_CONTEXT": "1",
                "ARC3_DRAIN_STOP_AT_SUMMARIES": "1",
                "ARC3_SUMMARY_REPLACES_HISTORY": "0",
                "ARC3_SUMMARY_ENABLE_THINKING": "0",
                "ARC3_SUMMARY_MAX_GEN": "12288",
            }
        )
        environment["PYTHONPATH"] = os.pathsep.join(
            filter(
                None,
                [
                    str(TOOL_AGENT_ROOT),
                    environment.get("PYTHONPATH", ""),
                ],
            )
        )
        code = r"""
from types import SimpleNamespace
from inference.agent import tool_agent as t

agent = object.__new__(t.ToolAgent)
agent._history_messages = [
    {"role": "user", "content": "old question"},
    {"role": "assistant", "content": "old response"},
]
agent._summary_context_tokens_since_attempt = 8192
agent._system_prompt = "system"
agent._max_output_tokens = 12288
agent._last_step_summary = None
agent._accumulate_usage_tokens = lambda *args, **kwargs: None
agent._note_history_evicted = lambda: None

class Result:
    usage = {"completion_tokens": 100}
    finish_reason = "stop"
    message = {
        "content": "summary " * 1000,
        "tool_calls": [],
    }

agent._chat_completion = lambda *args, **kwargs: Result()
events = []
agent._maybe_append_rolling_summary(
    lambda kind, text: events.append((kind, text)),
    [],
)
assert len(agent._history_messages) == 4
assert agent._history_messages[-2][t._CONTROL_MESSAGE_KEY] == "summary"
assert agent._history_messages[-1][t._CONTROL_MESSAGE_KEY] == "summary"
assert events[-1][0] == "ROLLING SUMMARY"
"""
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"stdout={result.stdout}\nstderr={result.stderr}",
        )

    def test_summary_aware_drain_stops_at_checkpoint(self) -> None:
        environment = dict(os.environ)
        environment.update(
            {
                "ARC3_CONTEXT_DRAIN_TOKENS": "20",
                "ARC3_CONTEXT_DRAIN_FLOOR_MODE": "1",
                "ARC3_DRAIN_STOP_AT_SUMMARIES": "1",
            }
        )
        environment["PYTHONPATH"] = os.pathsep.join(
            filter(
                None,
                [
                    str(TOOL_AGENT_ROOT),
                    environment.get("PYTHONPATH", ""),
                ],
            )
        )
        code = r"""
from inference.agent import tool_agent as t

agent = object.__new__(t.ToolAgent)
agent._context_budget_tokens = 50
agent._has_evicted = False
agent._context_was_trimmed = False
weights = {
    "system": 1,
    "old user": 40,
    "old response": 20,
    "summary request": 10,
    "summary reply": 10,
    "new user": 5,
    "new response": 5,
    "current user": 5,
}
messages = [
    {"role": "system", "content": "system"},
    {"role": "user", "content": "old user"},
    {"role": "assistant", "content": "old response"},
    t._mark_control_message(
        {"role": "user", "content": "summary request"},
        "summary",
    ),
    t._mark_control_message(
        {"role": "assistant", "content": "summary reply"},
        "summary",
    ),
    {"role": "user", "content": "new user"},
    {"role": "assistant", "content": "new response"},
    {"role": "user", "content": "current user"},
]
agent._estimate_request_input_tokens = (
    lambda messages, tools=None: sum(
        weights.get(str(message.get("content")), 0)
        for message in messages
    )
)
trimmed = agent._trim_messages_for_context(messages, preserve_recent=1)
assert trimmed[1][t._CONTROL_MESSAGE_KEY] == "summary"
assert trimmed[2][t._CONTROL_MESSAGE_KEY] == "summary"
assert trimmed[1]["content"] == "summary request"
assert trimmed[2]["content"] == "summary reply"
assert trimmed[-1]["content"] == "current user"
"""
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"stdout={result.stdout}\nstderr={result.stderr}",
        )


if __name__ == "__main__":
    unittest.main()
