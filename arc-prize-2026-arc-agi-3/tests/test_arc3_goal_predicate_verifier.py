"""Tests for observed-history goal predicate verification."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "research" / "work" / "dprime-base" / "ARC3-Inference"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

from src.arc3_episodic_controller import (
    patch_sandbox_source as patch_episodic,
)
from src.arc3_epistemic_controller import (
    patch_sandbox_source as patch_epistemic,
)
from src.arc3_goal_predicate_verifier import install, patch_sandbox_source


def frame(grid, step: int, level: int) -> dict:
    return {
        "ascii": "\n".join(
            "".join(str(value) for value in row) for row in grid
        ),
        "step": step,
        "level": level,
        "shape": [len(grid), len(grid[0])],
        "grid": grid,
    }


class GoalPredicateVerifierTests(unittest.TestCase):
    def setUp(self) -> None:
        from inference.agent import python_tool_sandbox

        self.sandbox = python_tool_sandbox
        source = patch_epistemic(
            patch_episodic(python_tool_sandbox._SANDBOX_BOOTSTRAP)
        )
        self.source = source
        self.sandbox._SANDBOX_BOOTSTRAP = patch_sandbox_source(source)

    def tearDown(self) -> None:
        self.sandbox._SANDBOX_BOOTSTRAP = self.source

    def test_patch_is_idempotent_and_compiles(self) -> None:
        patched = self.sandbox._SANDBOX_BOOTSTRAP
        self.assertEqual(patch_sandbox_source(patched), patched)
        compile(patched, "<goal-verifier>", "exec")

    def test_install_is_switchable_idempotent_and_reports_status(self) -> None:
        class FakeToolAgent:
            _system_prompt = "base system prompt"

            def _build_user_prompt(self, *_args, **_kwargs):
                return "base user prompt"

            def analyze(self, *_args, **_kwargs):
                return self._system_prompt

        original = self.sandbox._SANDBOX_BOOTSTRAP
        with tempfile.TemporaryDirectory() as directory:
            status_path = Path(directory) / "goal_verifier.json"
            disabled = install(
                FakeToolAgent,
                self.sandbox,
                enabled=False,
                status_path=status_path,
            )
            self.assertFalse(disabled["installed"])
            self.assertEqual(self.sandbox._SANDBOX_BOOTSTRAP, original)
            self.assertFalse(
                getattr(FakeToolAgent, "_arc3_goal_verifier_prompt", False)
            )

            enabled = install(
                FakeToolAgent,
                self.sandbox,
                enabled=True,
                status_path=status_path,
            )
            self.assertTrue(enabled["installed"])
            self.assertEqual(
                json.loads(status_path.read_text(encoding="utf-8"))[
                    "tool"
                ],
                "validate_goal_predicate",
            )
            agent = FakeToolAgent()
            self.assertIn(
                "OBSERVED GOAL PREDICATE VERIFIER",
                agent._build_user_prompt(),
            )
            self.assertIn(
                "OBSERVED GOAL PREDICATE VERIFIER",
                agent.analyze(),
            )
            self.assertNotIn(
                "OBSERVED GOAL PREDICATE VERIFIER",
                agent._build_user_prompt(),
            )

            installed_source = self.sandbox._SANDBOX_BOOTSTRAP
            again = install(
                FakeToolAgent,
                self.sandbox,
                enabled=True,
                status_path=status_path,
            )
            self.assertTrue(again["installed"])
            self.assertEqual(
                self.sandbox._SANDBOX_BOOTSTRAP,
                installed_source,
            )

    def test_predicate_is_checked_against_boundaries_and_negatives(self) -> None:
        initial = [[0] * 9 for _ in range(9)]
        near_goal = [row[:] for row in initial]
        near_goal[2][2] = 6
        goal = [row[:] for row in near_goal]
        goal[1][1] = 7
        after_goal = [row[:] for row in goal]
        after_goal[1][1] = 8
        goal_two = [row[:] for row in after_goal]
        goal_two[1][1] = 7
        goal_two[4][4] = 3
        after_goal_two = [row[:] for row in goal_two]
        after_goal_two[1][1] = 8
        later = [row[:] for row in after_goal_two]
        later[3][3] = 4
        final = [row[:] for row in later]
        final[5][5] = 5
        level_one_fillers = []
        for index in range(4):
            grid = [row[:] for row in initial]
            grid[6][index] = 6
            level_one_fillers.append(
                {
                    "action": "RIGHT",
                    "frame": frame(grid, index + 1, 1),
                    "result": {"gameplay_changed": True},
                    "last_action_result": {},
                }
            )
        level_two_fillers = []
        for index in range(2):
            grid = [row[:] for row in after_goal]
            grid[6][index] = 5
            level_two_fillers.append(
                {
                    "action": "RIGHT",
                    "frame": frame(grid, index + 10, 2),
                    "result": {"gameplay_changed": True},
                    "last_action_result": {},
                }
            )
        history_entries = [
            {
                "action": "RESET",
                "frame": frame(initial, 0, 1),
                "result": {},
                "last_action_result": {},
            },
            *level_one_fillers,
            {
                "action": "RIGHT",
                "frame": frame(near_goal, 5, 1),
                "result": {"gameplay_changed": True},
                "last_action_result": {},
            },
            {
                "action": "DOWN",
                "frame": frame(goal, 6, 1),
                "result": {"gameplay_changed": True},
                "last_action_result": {},
            },
            {
                "action": "INTERACT",
                "frame": frame(after_goal, 7, 2),
                "result": {"level_completed": True},
                "last_action_result": {},
            },
            *level_two_fillers,
            {
                "action": "RIGHT",
                "frame": frame(goal_two, 12, 2),
                "result": {"gameplay_changed": True},
                "last_action_result": {},
            },
            {
                "action": "DOWN",
                "frame": frame(after_goal_two, 13, 3),
                "result": {"level_completed": True},
                "last_action_result": {},
            },
            {
                "action": "RIGHT",
                "frame": frame(later, 14, 3),
                "result": {"gameplay_changed": True},
                "last_action_result": {},
            },
            {
                "action": "DOWN",
                "frame": frame(final, 15, 3),
                "result": {"gameplay_changed": True},
                "last_action_result": {},
            },
        ]
        state = {
            "current_frame": frame(final, 15, 3),
            "history": history_entries,
            "valid_actions": ["ACTION1", "ACTION2", "ACTION3", "ACTION4"],
            "last_action_result": {},
        }
        result = self.sandbox.run_sandboxed_python(
            code=(
                "def exact_goal(grid, history):\n"
                "    return grid[1][1] == 7\n"
                "report = validate_goal_predicate(exact_goal)\n"
                "low_support = validate_goal_predicate(\n"
                "    exact_goal, level=2\n"
                ")\n"
                "def wrong_goal(grid, history):\n"
                "    return False\n"
                "wrong = validate_goal_predicate(wrong_goal)\n"
                "def too_early(grid, history):\n"
                "    return grid[2][2] == 6 and grid[1][1] != 7\n"
                "early = validate_goal_predicate(too_early)\n"
                "def level_scoped(grid, history):\n"
                "    if any(\n"
                "        item['action'] in {'RESET', 'INTERACT'}\n"
                "        for item in history\n"
                "    ):\n"
                "        raise ValueError('cross-level history leaked')\n"
                "    return grid[1][1] == 7\n"
                "scoped = validate_goal_predicate(level_scoped, level=2)\n"
                "def action_goal(grid, history):\n"
                "    action(['ACTION1'])\n"
                "    return grid[1][1] == 7\n"
                "blocked = validate_goal_predicate(action_goal, mismatch_limit=3)\n"
                "stale = validate_goal_predicate(\n"
                "    exact_goal, level=1, min_boundaries=1\n"
                ")\n"
                "result = [\n"
                "    report, low_support, wrong, early, scoped,\n"
                "    blocked, stale,\n"
                "]\n"
            ),
            timeout_seconds=10,
            initial_state=state,
            action_handler=lambda *_args, **_kwargs: {},
        )
        self.assertEqual(result["error"], "")
        self.assertEqual(result["action_results"], [])
        (
            report,
            low_support,
            wrong,
            early,
            scoped,
            blocked,
            stale,
        ) = result["result"]
        self.assertEqual(report["boundary_observations"], 2)
        self.assertGreaterEqual(report["negative_observations"], 2)
        self.assertTrue(report["ready_for_goal_planning"])
        self.assertTrue(report["observed_history_consistent"])
        self.assertEqual(report["minimum_boundaries"], 2)
        self.assertEqual(report["scope"], "game_history_cross_level")
        self.assertEqual(report["current_level"], 3)
        self.assertTrue(report["current_scope_matches"])
        self.assertEqual(low_support["boundary_observations"], 1)
        self.assertLess(
            low_support["negative_observations"],
            low_support["minimum_negatives"],
        )
        self.assertTrue(low_support["observed_history_consistent"])
        self.assertEqual(low_support["minimum_negatives"], 10)
        self.assertFalse(low_support["ready_for_goal_planning"])
        self.assertIn(
            "insufficient_negative_support",
            low_support["blocking_reasons"],
        )
        self.assertIn(
            "insufficient_boundary_support",
            low_support["blocking_reasons"],
        )
        self.assertEqual(low_support["scope"], "single_level_diagnostic")
        self.assertIn(
            "single_level_diagnostic_only",
            low_support["blocking_reasons"],
        )
        self.assertEqual(wrong["false_negatives"][0]["predicted"], False)
        self.assertEqual(
            early["first_counterexample"]["kind"],
            "false_positive",
        )
        self.assertLess(
            early["false_positives"][0]["transition_index"],
            early["false_negatives"][0]["transition_index"],
        )
        self.assertEqual(scoped["errors"], [])
        self.assertTrue(scoped["observed_history_consistent"])
        self.assertEqual(
            blocked["first_counterexample"]["kind"],
            "error",
        )
        self.assertIn(
            "must not execute environment actions",
            blocked["errors"][0]["error"],
        )
        self.assertTrue(stale["current_scope_matches"] is False)
        self.assertFalse(stale["ready_for_goal_planning"])
        self.assertIn("stale_level_scope", stale["blocking_reasons"])


if __name__ == "__main__":
    unittest.main()
