"""Tests for the hypothesis-probe remote dev artifact audit."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.validate_arc3_hypothesis_probe_dev_output import audit


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


class HypothesisProbeDevAuditTests(unittest.TestCase):
    def test_complete_fixture_passes(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_json(
                root / "hypothesis_probe_install_status.json",
                {"installed": True, "enabled": True},
            )
            write_json(
                root / "hypothesis_probe_metrics" / "game-a.json",
                {
                    "metrics": {
                        "triggers": 2,
                        "context_drain_triggers": 1,
                        "no_progress_triggers": 1,
                        "allowed_action_calls": 2,
                        "blocked_batch_calls": 0,
                        "checkpoints_captured": 1,
                        "checkpoint_capture_failures": 0,
                        "carry_prompts_injected": 1,
                        "evidence_injected": 2,
                        "evidence_failures": 0,
                        "evidence_chars_total": 1100,
                        "max_evidence_chars_seen": 600,
                        "action_effect_transitions_total": 20,
                        "action_effect_chars_total": 500,
                        "action_effect_failures": 0,
                        "probe_results_recorded": 1,
                        "probe_noops": 0,
                        "probe_effective_actions": 1,
                        "click_continuations_exposed": 1,
                        "click_continuation_actions": 1,
                        "click_continuation_noops": 0,
                        "click_continuation_effective": 1,
                        "probe_feedback_injected": 1,
                    }
                },
            )
            write_json(
                root / "hypothesis_probe_metrics" / "game-b.json",
                {
                    "metrics": {
                        "triggers": 1,
                        "context_drain_triggers": 1,
                        "no_progress_triggers": 0,
                        "allowed_action_calls": 1,
                        "blocked_batch_calls": 0,
                        "checkpoints_captured": 1,
                        "checkpoint_capture_failures": 0,
                        "carry_prompts_injected": 0,
                        "evidence_injected": 1,
                        "evidence_failures": 0,
                        "evidence_chars_total": 500,
                        "max_evidence_chars_seen": 500,
                        "action_effect_transitions_total": 10,
                        "action_effect_chars_total": 300,
                        "action_effect_failures": 0,
                        "probe_results_recorded": 1,
                        "probe_noops": 0,
                        "probe_effective_actions": 1,
                        "click_continuations_exposed": 0,
                        "click_continuation_actions": 0,
                        "click_continuation_noops": 0,
                        "click_continuation_effective": 0,
                        "probe_feedback_injected": 0,
                    }
                },
            )
            (root / "arc3-hypothesis-probe-candidate.log").write_text(
                json.dumps(
                    [
                        {
                            "stream_name": "stdout",
                            "data": "HYPOTHESIS_PROBE_STATUS ok\n",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            memory_report = {
                "valid": True,
                "games": [{"actions": 10}, {"actions": 12}],
            }
            with mock.patch(
                "src.validate_arc3_hypothesis_probe_dev_output."
                "audit_memory_dev",
                return_value=memory_report,
            ):
                report = audit(root)
            self.assertTrue(report["valid"], report["checks"])
            self.assertEqual(report["derived"]["triggers"], 3)
            self.assertEqual(
                report["derived"]["action_effect_transitions_total"],
                30,
            )
            self.assertTrue(report["checks"]["probe_result_fed_back"])
            self.assertEqual(
                report["derived"]["click_continuation_actions"],
                1,
            )
            self.assertTrue(
                report["checks"]["click_operator_telemetry_consistent"]
            )

    def test_excessive_blocked_batches_fail(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_json(
                root / "hypothesis_probe_install_status.json",
                {"installed": True, "enabled": True},
            )
            write_json(
                root / "hypothesis_probe_metrics" / "game-a.json",
                {
                    "metrics": {
                        "triggers": 2,
                        "context_drain_triggers": 1,
                        "no_progress_triggers": 1,
                        "allowed_action_calls": 2,
                        "blocked_batch_calls": 1,
                    }
                },
            )
            (root / "arc3-hypothesis-probe-candidate.log").write_text(
                json.dumps(
                    [
                        {
                            "stream_name": "stdout",
                            "data": "HYPOTHESIS_PROBE_STATUS ok\n",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            with mock.patch(
                "src.validate_arc3_hypothesis_probe_dev_output."
                "audit_memory_dev",
                return_value={"valid": True, "games": [{"actions": 10}]},
            ):
                report = audit(root)
            self.assertFalse(report["valid"])
            self.assertFalse(
                report["checks"]["blocked_batch_fraction_within_gate"]
            )

    def test_inconsistent_click_telemetry_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_json(
                root / "hypothesis_probe_install_status.json",
                {"installed": True, "enabled": True},
            )
            write_json(
                root / "hypothesis_probe_metrics" / "game-a.json",
                {
                    "metrics": {
                        "triggers": 1,
                        "context_drain_triggers": 1,
                        "no_progress_triggers": 0,
                        "allowed_action_calls": 1,
                        "blocked_batch_calls": 0,
                        "checkpoints_captured": 1,
                        "checkpoint_capture_failures": 0,
                        "carry_prompts_injected": 0,
                        "evidence_injected": 1,
                        "evidence_failures": 0,
                        "evidence_chars_total": 500,
                        "max_evidence_chars_seen": 500,
                        "action_effect_transitions_total": 10,
                        "action_effect_chars_total": 300,
                        "action_effect_failures": 0,
                        "probe_results_recorded": 1,
                        "probe_noops": 0,
                        "probe_effective_actions": 1,
                        "probe_feedback_injected": 0,
                        "click_continuations_exposed": 0,
                        "click_continuation_actions": 1,
                        "click_continuation_noops": 0,
                        "click_continuation_effective": 1,
                    }
                },
            )
            (root / "arc3-hypothesis-probe-candidate.log").write_text(
                json.dumps(
                    [
                        {
                            "stream_name": "stdout",
                            "data": "HYPOTHESIS_PROBE_STATUS ok\n",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            with mock.patch(
                "src.validate_arc3_hypothesis_probe_dev_output."
                "audit_memory_dev",
                return_value={"valid": True, "games": [{"actions": 10}]},
            ):
                report = audit(root)
            self.assertFalse(report["valid"])
            self.assertFalse(
                report["checks"]["click_operator_telemetry_consistent"]
            )


if __name__ == "__main__":
    unittest.main()
