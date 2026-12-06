"""Tests for the public-parity summary-replacement arm."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

from src.validate_arc3_adaptive_floor_semantic_replacement_candidate import (
    validate,
)


ROOT = Path(__file__).resolve().parents[1]
TOOL_AGENT_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"


class AdaptiveFloorSemanticReplacementCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(
            report["confirmed_delta_vs_semantic_compaction"],
            0.0,
        )

    def test_harness_replaces_history_after_summary(self) -> None:
        environment = dict(os.environ)
        environment.update(
            {
                "ARC3_SUMMARY_INTERVAL_TOKENS": "8192",
                "ARC3_SUMMARY_TURN_CONTEXT": "1",
                "ARC3_DRAIN_STOP_AT_SUMMARIES": "1",
                "ARC3_SUMMARY_REPLACES_HISTORY": "1",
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
assert len(agent._history_messages) == 2
assert agent._history_messages[0][t._CONTROL_MESSAGE_KEY] == "summary"
assert agent._history_messages[1][t._CONTROL_MESSAGE_KEY] == "summary"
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


if __name__ == "__main__":
    unittest.main()
