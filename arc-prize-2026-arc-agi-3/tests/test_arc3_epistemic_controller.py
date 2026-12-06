"""Tests for the goal-first ARC3 epistemic tools."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "research" / "work" / "dprime-base" / "ARC3-Inference"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

from src.arc3_episodic_controller import (
    patch_sandbox_source as patch_episodic_sandbox,
)
from src.arc3_epistemic_controller import (
    EpistemicConfig,
    patch_sandbox_source,
    render_prompt,
)
from src.arc3_counterfactual_effect import (
    CounterfactualEffectModel,
    extract_features,
)
from src.arc3_click_effect import ClickEffectModel, rank_clicks


def frame(grid: list[list[int]], step: int) -> dict:
    return {
        "ascii": "\n".join(
            "".join(str(value) for value in row) for row in grid
        ),
        "step": step,
        "level": 1,
        "shape": [len(grid), len(grid[0])],
        "grid": grid,
    }


class EpistemicPromptTests(unittest.TestCase):
    def test_prompt_exposes_only_enabled_features(self) -> None:
        config = EpistemicConfig(
            roles=True,
            goals=False,
            routing=True,
            supervisor=False,
            candidates=True,
        )
        prompt = render_prompt(config)
        self.assertIn("object_roles", prompt)
        self.assertIn("hierarchical_lookup", prompt)
        self.assertIn("candidate_actions", prompt)
        self.assertNotIn("goal_hypotheses", prompt)
        self.assertNotIn("supervisor_status", prompt)

    def test_sandbox_patch_is_idempotent(self) -> None:
        from inference.agent import python_tool_sandbox

        source = patch_episodic_sandbox(
            python_tool_sandbox._SANDBOX_BOOTSTRAP
        )
        patched = patch_sandbox_source(source)
        self.assertEqual(patch_sandbox_source(patched), patched)
        compile(patched, "<epistemic-sandbox>", "exec")


class EpistemicSandboxTests(unittest.TestCase):
    def setUp(self) -> None:
        from inference.agent import python_tool_sandbox

        self.sandbox = python_tool_sandbox
        self.original = python_tool_sandbox._SANDBOX_BOOTSTRAP
        self.sandbox._SANDBOX_BOOTSTRAP = patch_sandbox_source(
            patch_episodic_sandbox(self.original)
        )

    def tearDown(self) -> None:
        self.sandbox._SANDBOX_BOOTSTRAP = self.original

    def _initial_state(self) -> dict:
        before = [[0 for _ in range(9)] for _ in range(9)]
        before[4][2] = 1
        before[2][6] = 2
        after = [row[:] for row in before]
        after[4][2] = 0
        after[4][3] = 1
        return {
            "current_frame": frame(after, 2),
            "history": [
                {
                    "action": "RESET",
                    "frame": frame(before, 0),
                    "result": {},
                    "last_action_result": {},
                },
                {
                    "action": "RIGHT",
                    "frame": frame(after, 1),
                    "result": {"gameplay_changed": True},
                    "last_action_result": {},
                },
            ],
            "valid_actions": [
                "ACTION1",
                "ACTION2",
                "ACTION3",
                "ACTION4",
                "ACTION5",
                "ACTION6",
            ],
            "last_action_result": {},
        }

    def test_roles_goals_candidates_and_supervisor_are_advisory(self) -> None:
        result = self.sandbox.run_sandboxed_python(
            code=(
                "roles = object_roles()\n"
                "goals = goal_hypotheses()\n"
                "routes = route_table()\n"
                "retrieval = retrieve_similar_objects(area_min=1, area_max=16)\n"
                "candidates = candidate_actions(limit=5)\n"
                "supervisor = supervisor_status()\n"
                "effects = counterfactual_effect_scores(limit=5)\n"
                "clicks = counterfactual_click_scores(limit=5)\n"
                "def exact_model(grid, action, level):\n"
                "    return {'effect': 'gameplay_change'}\n"
                "world = validate_world_model(exact_model, stop_on_mismatch=True)\n"
                "result = [roles, goals, routes, retrieval, candidates, supervisor, effects, clicks, world]\n"
            ),
            timeout_seconds=10,
            initial_state=self._initial_state(),
            action_handler=lambda *_args, **_kwargs: {},
        )
        self.assertEqual(result["error"], "")
        roles, goals, routes, retrieval, candidates, supervisor, effects, clicks, world = result["result"]
        self.assertEqual(
            roles["roles"][0]["role"],
            "controlled_entity_candidate",
        )
        self.assertEqual(
            roles["movement_evidence"][0]["evidence_id"],
            "T000002",
        )
        self.assertEqual(goals["hypotheses"][0]["hypothesis_id"], "H1")
        self.assertEqual(routes["primary_route"], "control_object_relative")
        self.assertTrue(retrieval["objects"])
        self.assertIn("advisory", candidates["claim_boundary"])
        self.assertEqual(supervisor["phase"], "EXPLORE")
        self.assertTrue(supervisor["frontier_untested_actions"])
        self.assertEqual(
            effects["model"],
            "official_public_counterfactual_logistic_v1",
        )
        self.assertTrue(effects["scores"])
        self.assertEqual(
            clicks["model"],
            "official_public_click_extratrees_v1",
        )
        self.assertTrue(clicks["scores"])
        self.assertEqual(world["accuracy"], 1.0)
        self.assertFalse(world["ready_for_planning"])

    def test_hierarchical_lookup_reports_support_and_forecast(self) -> None:
        grid = [[0 for _ in range(9)] for _ in range(9)]
        moved_once = [row[:] for row in grid]
        moved_once[4][2] = 1
        moved_twice = [row[:] for row in grid]
        moved_twice[4][3] = 1
        moved_again = [row[:] for row in grid]
        moved_again[4][4] = 1
        initial = {
            "current_frame": frame(moved_again, 3),
            "history": [
                {
                    "action": "RESET",
                    "frame": frame(grid, 0),
                    "result": {},
                    "last_action_result": {},
                },
                {
                    "action": "RIGHT",
                    "frame": frame(moved_once, 1),
                    "result": {"gameplay_changed": True},
                    "last_action_result": {},
                },
                {
                    "action": "RIGHT",
                    "frame": frame(moved_twice, 2),
                    "result": {"gameplay_changed": True},
                    "last_action_result": {},
                },
                {
                    "action": "RIGHT",
                    "frame": frame(moved_again, 3),
                    "result": {"gameplay_changed": True},
                    "last_action_result": {},
                },
            ],
            "valid_actions": ["ACTION4"],
            "last_action_result": {},
        }
        result = self.sandbox.run_sandboxed_python(
            code=(
                "lookup = hierarchical_lookup('RIGHT', ref=None, phase_mod=1)\n"
                "forecast = forecast_effect('RIGHT')\n"
                "result = [lookup, forecast]\n"
            ),
            timeout_seconds=10,
            initial_state=initial,
            action_handler=lambda *_args, **_kwargs: {},
        )
        self.assertEqual(result["error"], "")
        lookup, forecast = result["result"]
        self.assertIsNotNone(lookup["selected"])
        self.assertGreaterEqual(lookup["selected"]["support"], 1)
        self.assertEqual(forecast["forecast"], "gameplay_change")

    def test_world_model_mismatch_is_a_counterexample(self) -> None:
        result = self.sandbox.run_sandboxed_python(
            code=(
                "def wrong_model(grid, action, level):\n"
                "    return {'effect': 'noop'}\n"
                "result = validate_world_model(wrong_model)\n"
            ),
            timeout_seconds=10,
            initial_state=self._initial_state(),
            action_handler=lambda *_args, **_kwargs: {},
        )
        self.assertEqual(result["error"], "")
        report = result["result"]
        self.assertEqual(report["accuracy"], 0.0)
        self.assertFalse(report["ready_for_planning"])
        self.assertEqual(
            report["mismatches"][0]["evidence_id"],
            "T000002",
        )

    def test_counterfactual_effect_matches_exported_model(self) -> None:
        state = self._initial_state()
        result = self.sandbox.run_sandboxed_python(
            code="result = counterfactual_effect_scores(limit=5)",
            timeout_seconds=10,
            initial_state=state,
            action_handler=lambda *_args, **_kwargs: {},
        )
        self.assertEqual(result["error"], "")
        scores = {
            item["action"]: item["effective_probability"]
            for item in result["result"]["scores"]
        }
        model = CounterfactualEffectModel.load(
            ROOT / "models" / "arc3_counterfactual_effect_logistic_v1.json"
        )
        board = [
            [int(value) for value in row]
            for row in state["current_frame"]["grid"]
        ]
        expected = float(
            model.predict(
                [
                    extract_features(
                        np.asarray(board),
                        4,
                        [4],
                    )
                ]
            )[0]
        )
        self.assertAlmostEqual(scores["RIGHT"], expected, places=4)

    def test_click_effect_matches_exported_model(self) -> None:
        state = self._initial_state()
        result = self.sandbox.run_sandboxed_python(
            code="result = counterfactual_click_scores(limit=5)",
            timeout_seconds=10,
            initial_state=state,
            action_handler=lambda *_args, **_kwargs: {},
        )
        self.assertEqual(result["error"], "")
        scores = result["result"]["scores"]
        model = ClickEffectModel.load(
            ROOT / "models" / "arc3_click_effect_extratrees_v1.json"
        )
        expected = rank_clicks(
            model,
            np.asarray(state["current_frame"]["grid"]),
            recent_actions=["RIGHT"],
            limit=5,
        )
        self.assertEqual(
            [(item["row"], item["col"]) for item in scores],
            [(item["row"], item["col"]) for item in expected],
        )
        for actual, reference in zip(scores, expected):
            self.assertAlmostEqual(
                actual["effective_probability"],
                reference["effective_probability"],
                places=4,
            )


if __name__ == "__main__":
    unittest.main()
