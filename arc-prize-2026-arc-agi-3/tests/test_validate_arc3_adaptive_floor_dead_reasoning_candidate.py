"""Tests for the dead-reasoning context-stub candidate."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

from src.validate_arc3_adaptive_floor_dead_reasoning_candidate import validate


ROOT = Path(__file__).resolve().parents[1]
TOOL_AGENT_ROOT = ROOT / "research/work/dprime-patched/ARC3-Inference"


class AdaptiveFloorDeadReasoningCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(
            report["confirmed_delta_vs_length_nudge"],
            0.0,
        )

    def test_harness_reads_dead_reasoning_switch_at_runtime(self) -> None:
        environment = dict(os.environ)
        environment["ARC3_STUB_DEAD_REASONING"] = "1"
        environment["PYTHONPATH"] = os.pathsep.join(
            filter(
                None,
                [
                    str(TOOL_AGENT_ROOT),
                    environment.get("PYTHONPATH", ""),
                ],
            )
        )
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "from inference.agent import tool_agent; "
                    "assert tool_agent._stub_dead_reasoning_enabled() is True"
                ),
            ],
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
