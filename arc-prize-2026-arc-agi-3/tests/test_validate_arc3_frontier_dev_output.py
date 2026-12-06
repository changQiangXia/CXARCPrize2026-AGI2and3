"""Tests for the frontier remote-dev output audit."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.validate_arc3_frontier_dev_output import validate


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


class FrontierDevOutputTests(unittest.TestCase):
    def _fixture(self, root: Path) -> None:
        _write(
            root / "frontier_controller_install.json",
            {
                "prediction_gate": {"installed": True},
                "prediction_self_test": {"ok": True},
                "episodic_controller": {"installed": True},
                "runtime_postprocess": {"installed": True},
            },
        )
        _write(
            root / "prediction_gate_status.json",
            {"installed": True, "queue_barrier_policy": "hud_only"},
        )
        _write(
            root / "prediction_gate_metrics.json",
            {
                "action_steps": 2,
                "queue_barrier_policy": "hud_only",
            },
        )
        _write(root / "episodic_install_status.json", {"installed": True})
        _write(root / "runtime_postprocess_status.json", {"installed": True})
        _write(root / "hypothesis_probe_install_status.json", {"installed": True})
        session = root / "episodic_store" / "gtest"
        _write(
            session / "manifest.json",
            {"transition_count": 1, "current_level": 1},
        )
        _write(
            session / "playbook.json",
            {
                "facts": [
                    {
                        "fact_id": "PB0001",
                        "status": "verified",
                        "evidence": ["T000001"],
                    }
                ]
            },
        )
        (session / "events.jsonl").write_text(
            json.dumps(
                {
                    "evidence_id": "T000001",
                    "action": "UP",
                    "effect": "gameplay_change",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        _write(root / "episodic_metrics" / "gtest.json", {"metrics": {}})
        artifacts = root / "artifacts"
        artifacts.mkdir()
        (artifacts / "gtest_p0_events.jsonl").write_text(
            json.dumps({"type": "action", "action_num": 1})
            + "\n",
            encoding="utf-8",
        )

    def test_complete_frontier_output_passes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._fixture(root)
            report = validate(root)
            self.assertTrue(report["ok"], report["failed"])
            self.assertEqual(report["action_count"], 1)
            self.assertEqual(report["transition_count"], 1)

    def test_missing_playbook_evidence_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._fixture(root)
            playbook = (
                root
                / "episodic_store"
                / "gtest"
                / "playbook.json"
            )
            payload = json.loads(playbook.read_text())
            payload["facts"][0]["evidence"] = ["T999999"]
            playbook.write_text(json.dumps(payload), encoding="utf-8")
            report = validate(root)
            self.assertFalse(report["ok"])
            self.assertIn("playbook_evidence_integrity", report["failed"])

    def test_fatal_log_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._fixture(root)
            (root / "run.log").write_text(
                "Traceback (most recent call last):\nRuntimeError: boom\n",
                encoding="utf-8",
            )
            report = validate(root)
            self.assertFalse(report["ok"])
            self.assertIn("no_fatal_logs", report["failed"])

    def test_epistemic_status_is_required_when_requested(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._fixture(root)
            install = {
                "installed": True,
                "enabled": True,
                "tools": [
                    "object_roles",
                    "goal_hypotheses",
                    "hierarchical_lookup",
                    "route_table",
                    "retrieve_similar_objects",
                    "forecast_effect",
                    "supervisor_status",
                    "candidate_actions",
                    "validate_world_model",
                    "counterfactual_effect_scores",
                    "counterfactual_click_scores",
                ],
                "claim_boundary": (
                    "observable tools only; no autonomous action"
                ),
            }
            _write(root / "epistemic_controller_install.json", install)
            _write(
                root / "epistemic_controller_status.json",
                install,
            )
            report = validate(root, expect_epistemic=True)
            self.assertTrue(report["ok"], report["failed"])
            self.assertTrue(report["checks"]["epistemic_tools_complete"])

    def test_lean_epistemic_excludes_learned_priors(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._fixture(root)
            install = {
                "installed": True,
                "enabled": True,
                "tools": [
                    "object_roles",
                    "goal_hypotheses",
                    "hierarchical_lookup",
                    "route_table",
                    "retrieve_similar_objects",
                    "forecast_effect",
                    "supervisor_status",
                    "candidate_actions",
                    "validate_world_model",
                ],
                "claim_boundary": (
                    "observable tools only; no autonomous action"
                ),
            }
            _write(root / "epistemic_controller_install.json", install)
            _write(
                root / "epistemic_controller_status.json",
                install,
            )
            report = validate(
                root,
                expect_epistemic=True,
                expect_learned_priors=False,
            )
            self.assertTrue(report["ok"], report["failed"])
            self.assertTrue(
                report["checks"]["learned_prior_switch_matches"]
            )

    def test_phase_failure_status_contract(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._fixture(root)
            _write(
                root / "runtime_postprocess_status.json",
                {
                    "installed": True,
                    "config": {
                        "phase_failure_guard": True,
                        "phase_failure_hints": False,
                        "phase_failure_history": 3,
                        "phase_failure_max_keys": 128,
                        "phase_failure_hint_limit": 2,
                    },
                    "metrics": {
                        "phase_failure_records": 4,
                        "phase_failure_blocks": 2,
                        "phase_failure_overrides": 1,
                        "phase_failure_invalidations": 1,
                        "phase_failure_successful_overrides": 1,
                        "phase_failure_witness_hints": 1,
                        "phase_failure_fallback_hints": 0,
                        "phase_failure_evictions": 0,
                    },
                    "state": {
                        "phase_failure_keys": 3,
                        "phase_success_keys": 2,
                    },
                },
            )
            report = validate(root, expect_phase_failure=True)
            self.assertTrue(report["ok"], report["failed"])
            self.assertTrue(
                report["checks"]["phase_failure_guard_enabled"]
            )
            self.assertTrue(
                report["checks"]["phase_failure_metrics_complete"]
            )

    def test_phase_failure_status_rejects_unbounded_memory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._fixture(root)
            _write(
                root / "runtime_postprocess_status.json",
                {
                    "installed": True,
                    "config": {
                        "phase_failure_guard": True,
                        "phase_failure_hints": False,
                        "phase_failure_history": 3,
                        "phase_failure_max_keys": 128,
                        "phase_failure_hint_limit": 2,
                    },
                    "metrics": {
                        "phase_failure_records": 4,
                        "phase_failure_blocks": 2,
                        "phase_failure_overrides": 1,
                        "phase_failure_invalidations": 1,
                        "phase_failure_successful_overrides": 1,
                        "phase_failure_witness_hints": 1,
                        "phase_failure_fallback_hints": 0,
                        "phase_failure_evictions": 0,
                    },
                    "state": {
                        "phase_failure_keys": 129,
                        "phase_success_keys": 2,
                    },
                },
            )
            report = validate(root, expect_phase_failure=True)
            self.assertFalse(report["ok"])
            self.assertIn(
                "phase_failure_keys_bounded",
                report["failed"],
            )


if __name__ == "__main__":
    unittest.main()
