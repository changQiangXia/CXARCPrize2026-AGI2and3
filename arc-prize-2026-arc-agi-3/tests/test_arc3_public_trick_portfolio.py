"""Tests for the public ARC3 trick registry and safe profile modes."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.arc3_public_trick_portfolio import (
    PUBLIC_TRICKS,
    build_status,
    install,
)


class PublicTrickPortfolioTests(unittest.TestCase):
    def test_registry_is_unique_and_comprehensive(self) -> None:
        identifiers = [trick.id for trick in PUBLIC_TRICKS]
        self.assertGreaterEqual(len(identifiers), 25)
        self.assertEqual(len(identifiers), len(set(identifiers)))
        self.assertTrue(all(trick.source for trick in PUBLIC_TRICKS))
        self.assertTrue(all(trick.guard for trick in PUBLIC_TRICKS))

    def test_v3_profile_disables_optional_public_tricks(self) -> None:
        env = {
            "ARC3_SOLVED_LEVEL_MEMORY": "1",
            "ARC3_SLM_ACTION_PRIOR": "0",
            "ARC3_NOOP_REPEAT_GUARD": "0",
            "ARC3_ADAPTIVE_CONTEXT_BUDGET": "0",
        }
        status = build_status(profile="v3", environ=env)
        modes = {item["id"]: item["mode"] for item in status["tricks"]}
        self.assertEqual(modes["cache_safe_solved_memory"], "on")
        self.assertEqual(modes["top3_action_prior"], "off")
        self.assertEqual(modes["noop_repeat_guard"], "off")
        self.assertEqual(modes["dynamic_image_scale"], "off")
        self.assertFalse(
            status["degradation_policy"]["hard_action_stop"]
        )

    def test_adaptive_profile_keeps_high_risk_layers_inactive(self) -> None:
        env = {
            "ARC3_SOLVED_LEVEL_MEMORY": "1",
            "ARC3_SLM_ACTION_PRIOR": "1",
            "ARC3_NOOP_REPEAT_GUARD": "1",
            "ARC3_ADAPTIVE_CONTEXT_BUDGET": "1",
            "ARC3_PREDICTION_GATE": "0",
            "ARC3_EPISODIC_MEMORY": "0",
            "ARC3_GOAL_PREDICATE_VERIFIER": "0",
            "ARC3_DEATH_REPEAT_GUARD": "0",
        }
        status = build_status(profile="adaptive", environ=env)
        modes = {item["id"]: item["mode"] for item in status["tricks"]}
        self.assertEqual(modes["cache_safe_solved_memory"], "on")
        self.assertEqual(modes["top3_action_prior"], "on")
        self.assertEqual(modes["noop_repeat_guard"], "on")
        self.assertEqual(modes["dynamic_image_scale"], "on")
        self.assertIn(modes["prediction_gate"], {"off", "shadow"})
        self.assertIn(modes["active_evidence_delta"], {"off", "shadow"})
        self.assertIn(
            modes["goal_predicate_verifier"],
            {"off", "shadow"},
        )
        self.assertIn(modes["death_repeat_guard"], {"off", "shadow"})
        self.assertEqual(
            status["rollback_target"],
            "exact memory-v3 method set",
        )

    def test_install_writes_status_without_authorizing_remote_actions(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "status.json"
            status = install(
                profile="adaptive_floor",
                status_path=destination,
                environ={
                    "ARC3_SOLVED_LEVEL_MEMORY": "1",
                    "ARC3_ADAPTIVE_CONTEXT_BUDGET": "1",
                },
            )
            saved = json.loads(destination.read_text(encoding="utf-8"))
        self.assertEqual(saved["profile"], "adaptive_floor")
        self.assertEqual(len(saved["tricks"]), len(status["tricks"]))
        self.assertNotIn("authorization", saved)


if __name__ == "__main__":
    unittest.main()
