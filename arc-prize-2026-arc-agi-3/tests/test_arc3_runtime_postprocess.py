"""Tests for reversible runtime guards around ARC3 action calls."""

from __future__ import annotations

import gc
import concurrent.futures
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "research" / "work" / "dprime-base" / "ARC3-Inference"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

from src.arc3_runtime_postprocess import (
    RuntimeConfig,
    RuntimeController,
    RuntimePostprocessError,
    action_signature,
    interior_state_key,
    install,
    install_sandbox_process_cleanup,
    phase_failure_key,
)


class RuntimeControllerTests(unittest.TestCase):
    def test_environment_config_parses_integer_breaker(self) -> None:
        config = RuntimeConfig.from_env(
            {
                "ARC3_RUNTIME_POSTPROCESS": "1",
                "ARC3_MAX_NO_ACTION_TURNS": "3",
                "ARC3_FIRST_ACTION_DEADLINE_SECONDS": "1200",
                "ARC3_PHASE_FAILURE_GUARD": "1",
                "ARC3_PHASE_FAILURE_HINTS": "1",
                "ARC3_PHASE_FAILURE_HISTORY": "4",
                "ARC3_PHASE_FAILURE_MAX_KEYS": "32",
                "ARC3_PHASE_FAILURE_HINT_LIMIT": "3",
                "ARC3_PHASE_FAILURE_KEY_MODE": "action_phase",
                "ARC3_PHASE_FAILURE_PHASE_PERIOD": "8",
            }
        )
        self.assertEqual(config.max_no_action_turns, 3)
        self.assertEqual(config.first_action_deadline_seconds, 1200.0)
        self.assertTrue(config.phase_failure_guard)
        self.assertTrue(config.phase_failure_hints)
        self.assertEqual(config.phase_failure_history, 4)
        self.assertEqual(config.phase_failure_max_keys, 32)
        self.assertEqual(config.phase_failure_hint_limit, 3)
        self.assertEqual(config.phase_failure_key_mode, "action_phase")
        self.assertEqual(config.phase_failure_phase_period, 8)

    def test_phase_key_mode_defaults_to_context(self) -> None:
        config = RuntimeConfig.from_env(
            {"ARC3_PHASE_FAILURE_KEY_MODE": "invalid"}
        )
        self.assertEqual(config.phase_failure_key_mode, "context")
        self.assertEqual(config.phase_failure_phase_period, 4)

    def test_noop_latches_only_the_same_immediate_action(self) -> None:
        controller = RuntimeController(RuntimeConfig())
        controller.observe_summary(
            {
                "executed_count": 1,
                "executed_actions": ["UP"],
                "board_changed": False,
                "gameplay_changed": False,
                "end_action_num": 1,
                "level": 1,
            }
        )
        with self.assertRaises(RuntimePostprocessError):
            controller.check_actions([{"action": "UP"}])
        controller.check_actions([{"action": "UP"}])
        self.assertEqual(controller.metrics.repeat_guard_blocks, 1)
        self.assertEqual(controller.metrics.repeat_guard_overrides, 1)
        controller.observe_summary(
            {
                "executed_count": 1,
                "executed_actions": ["LEFT"],
                "board_changed": False,
                "gameplay_changed": False,
                "end_action_num": 2,
                "level": 1,
            }
        )
        controller.check_actions([{"action": "RIGHT"}])

    def test_different_action_clears_latch(self) -> None:
        controller = RuntimeController(RuntimeConfig())
        controller.observe_summary(
            {
                "executed_count": 1,
                "executed_actions": ["UP"],
                "board_changed": True,
                "gameplay_changed": False,
                "end_action_num": 1,
                "level": 1,
            }
        )
        controller.check_actions([{"action": "LEFT"}])
        self.assertIsNone(controller.latched_action)

    def test_gameplay_effect_clears_latch(self) -> None:
        controller = RuntimeController(RuntimeConfig())
        controller.observe_summary(
            {
                "executed_count": 1,
                "executed_actions": ["UP"],
                "board_changed": False,
                "gameplay_changed": False,
                "end_action_num": 1,
                "level": 1,
            }
        )
        controller.observe_summary(
            {
                "executed_count": 1,
                "executed_actions": ["DOWN"],
                "board_changed": True,
                "gameplay_changed": True,
                "end_action_num": 2,
                "level": 1,
            }
        )
        self.assertIsNone(controller.latched_action)
        controller.check_actions([{"action": "UP"}])

    def test_mouse_coordinates_are_part_of_signature(self) -> None:
        self.assertEqual(
            action_signature({"action": "MOUSE", "row": 4, "col": 7}),
            "MOUSE(4,7)",
        )
        self.assertEqual(
            action_signature("MOUSE(row=4, col=7)"),
            "MOUSE(4,7)",
        )
        self.assertEqual(
            action_signature("MOUSE(ROW=4, COL=7)"),
            "MOUSE(4,7)",
        )
        self.assertEqual(
            action_signature("CLICK(4, 7)"),
            "MOUSE(4,7)",
        )
        self.assertNotEqual(
            action_signature("MOUSE(row=4, col=7)"),
            action_signature("MOUSE(row=7, col=4)"),
        )
        self.assertEqual(action_signature("SPACE"), "INTERACT")
        self.assertEqual(action_signature("ACTION5"), "INTERACT")

    def test_phase_failure_key_ignores_hud_but_uses_history(self) -> None:
        grid = [[0] * 8 for _ in range(8)]
        hud = [row[:] for row in grid]
        hud[0][0] = 9
        hud[7][7] = 8
        self.assertEqual(
            interior_state_key(grid),
            interior_state_key(hud),
        )
        self.assertNotEqual(
            phase_failure_key(grid, 1, "UP", ()),
            phase_failure_key(
                grid,
                1,
                "UP",
                (("LEFT", "noop"),),
            ),
        )

    def test_action_phase_key_uses_level_local_step(self) -> None:
        controller = RuntimeController(
            RuntimeConfig(
                immediate_repeat_latch=False,
                phase_failure_guard=True,
                phase_failure_key_mode="action_phase",
                phase_failure_phase_period=4,
            )
        )
        grid = [[0] * 8 for _ in range(8)]
        allowed, _ = controller.check_phase_failure(grid, "UP")
        self.assertFalse(allowed)
        key = controller.pending_phase_key
        self.assertIsNotNone(key)
        self.assertEqual(key[-1], ("action_step", 1))
        controller.observe_summary(
            {
                "executed_count": 1,
                "executed_actions": ["UP"],
                "board_changed": False,
                "gameplay_changed": False,
                "end_action_num": 1,
                "level": 1,
            }
        )
        self.assertIn(key, controller.phase_failures)

        controller.last_action_num = 4
        blocked, _ = controller.check_phase_failure(grid, "UP")
        self.assertTrue(blocked)

    def test_reset_restarts_action_phase_count(self) -> None:
        controller = RuntimeController(
            RuntimeConfig(
                immediate_repeat_latch=False,
                phase_failure_guard=True,
                phase_failure_key_mode="action_phase",
            )
        )
        controller.observe_summary(
            {
                "executed_count": 1,
                "executed_actions": ["RESET"],
                "board_changed": True,
                "gameplay_changed": False,
                "end_action_num": 8,
                "level": 1,
            }
        )
        self.assertEqual(controller.level_start_action_num, 8)
        self.assertEqual(controller._current_level_step(), 1)
        key = controller._phase_key([[0] * 8 for _ in range(8)], "UP")
        self.assertEqual(key[-1], ("action_step", 1))

    def test_known_phase4_conflict_remains_overridable(self) -> None:
        controller = RuntimeController(
            RuntimeConfig(
                immediate_repeat_latch=False,
                phase_failure_guard=True,
                phase_failure_key_mode="action_phase",
                phase_failure_phase_period=4,
            )
        )
        grid = [[0] * 8 for _ in range(8)]
        controller.last_action_num = 208
        controller.phase_failures[
            phase_failure_key(grid, 1, "UP", (), phase=1)
        ] = 1
        blocked, detail = controller.check_phase_failure(grid, "UP")
        self.assertTrue(blocked)
        self.assertIn("repeat it once more to override", detail)
        allowed, _ = controller.check_phase_failure(grid, "UP")
        self.assertFalse(allowed)
        self.assertFalse(
            controller.check_phase_failure(grid, {"action": "RIGHT"})[0]
        )

    def test_phase_failure_blocks_then_overrides_and_success_invalidates(
        self,
    ) -> None:
        controller = RuntimeController(
            RuntimeConfig(
                immediate_repeat_latch=False,
                phase_failure_guard=True,
                phase_failure_hints=True,
            )
        )
        grid = [[0] * 8 for _ in range(8)]
        key = phase_failure_key(grid, 1, "UP", ())
        controller.phase_failures[key] = 1
        blocked, detail = controller.check_phase_failure(grid, "UP")
        self.assertTrue(blocked)
        self.assertIn("reversible phase-aware failure memory", detail)
        allowed, _ = controller.check_phase_failure(grid, "UP")
        self.assertFalse(allowed)
        self.assertEqual(controller.metrics.phase_failure_blocks, 1)
        self.assertEqual(controller.metrics.phase_failure_overrides, 1)
        controller.observe_summary(
            {
                "executed_count": 1,
                "executed_actions": ["UP"],
                "board_changed": True,
                "gameplay_changed": True,
                "end_action_num": 1,
                "level": 1,
            }
        )
        self.assertNotIn(key, controller.phase_failures)
        self.assertEqual(
            controller.metrics.phase_failure_invalidations,
            1,
        )
        self.assertEqual(
            controller.metrics.phase_failure_successful_overrides,
            1,
        )

    def test_phase_failure_prefers_observed_witness(self) -> None:
        controller = RuntimeController(
            RuntimeConfig(
                immediate_repeat_latch=False,
                phase_failure_guard=True,
                phase_failure_hints=True,
            )
        )
        grid = [[0] * 8 for _ in range(8)]
        failed = phase_failure_key(grid, 1, "UP", ())
        witness = phase_failure_key(grid, 1, "RIGHT", ())
        controller.phase_failures[failed] = 1
        controller.phase_successes[witness] = 1
        blocked, detail = controller.check_phase_failure(
            grid,
            "UP",
            ["ACTION2", "ACTION4"],
        )
        self.assertTrue(blocked)
        self.assertIn("Observed alternatives", detail)
        self.assertIn("RIGHT", detail)
        self.assertEqual(
            controller.metrics.phase_failure_witness_hints,
            1,
        )

    def test_phase_failure_falls_back_to_low_recent_legal_action(self) -> None:
        controller = RuntimeController(
            RuntimeConfig(
                immediate_repeat_latch=False,
                phase_failure_guard=True,
                phase_failure_hints=True,
            ),
        )
        grid = [[0] * 8 for _ in range(8)]
        controller.phase_failures[
            phase_failure_key(grid, 1, "UP", ())
        ] = 1
        blocked, detail = controller.check_phase_failure(
            grid,
            "UP",
            ["ACTION1", "ACTION2", "ACTION3", "RESET"],
        )
        self.assertTrue(blocked)
        self.assertIn("Low-recent legal actions", detail)
        self.assertIn("DOWN", detail)
        self.assertIn("LEFT", detail)
        self.assertEqual(
            controller.metrics.phase_failure_fallback_hints,
            1,
        )

    def test_phase_failure_witness_can_name_mouse_coordinate(self) -> None:
        controller = RuntimeController(
            RuntimeConfig(
                immediate_repeat_latch=False,
                phase_failure_guard=True,
                phase_failure_hints=True,
            )
        )
        grid = [[0] * 8 for _ in range(8)]
        failed = phase_failure_key(
            grid,
            1,
            "MOUSE(row=3, col=3)",
            (),
        )
        witness = phase_failure_key(
            grid,
            1,
            "MOUSE(row=3, col=4)",
            (),
        )
        controller.phase_failures[failed] = 1
        controller.phase_successes[witness] = 1
        blocked, detail = controller.check_phase_failure(
            grid,
            {"action": "MOUSE", "row": 3, "col": 3},
            ["ACTION6"],
        )
        self.assertTrue(blocked)
        self.assertIn("MOUSE(3,4)", detail)

    def test_level_change_and_reset_clear_phase_failures(self) -> None:
        controller = RuntimeController(
            RuntimeConfig(
                immediate_repeat_latch=False,
                phase_failure_guard=True,
            )
        )
        grid = [[0] * 8 for _ in range(8)]
        key = phase_failure_key(grid, 1, "UP", ())
        controller.phase_failures[key] = 1
        controller.phase_history.append(("UP", "noop"))
        controller.observe_summary(
            {
                "executed_count": 1,
                "executed_actions": ["RIGHT"],
                "board_changed": True,
                "gameplay_changed": True,
                "end_action_num": 1,
                "level": 2,
            }
        )
        self.assertFalse(controller.phase_failures)
        self.assertFalse(controller.phase_history)
        controller.phase_failures[key] = 1
        controller.observe_summary(
            {
                "executed_count": 1,
                "executed_actions": ["RESET"],
                "board_changed": True,
                "gameplay_changed": False,
                "end_action_num": 2,
                "level": 2,
            }
        )
        self.assertFalse(controller.phase_failures)


class RuntimeInstallTests(unittest.TestCase):
    def test_sandbox_subprocess_pipes_are_closed(self) -> None:
        from inference.agent import python_tool_sandbox as sandbox

        status = install_sandbox_process_cleanup()
        self.assertTrue(status["installed"])
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            for _ in range(2):
                result = sandbox.run_sandboxed_python(
                    code="result = 1",
                    timeout_seconds=5,
                    initial_state={
                        "current_frame": None,
                        "history": [],
                        "valid_actions": [],
                    },
                    action_handler=lambda *_args, **_kwargs: {},
                )
                self.assertEqual(result["error"], "")
            gc.collect()
        self.assertFalse(
            [
                warning
                for warning in caught
                if issubclass(warning.category, ResourceWarning)
                and "unclosed file" in str(warning.message)
            ]
        )

    def test_action_guard_returns_visible_overridable_refusal(self) -> None:
        class FakeAgent:
            def analyze(self, *_args, **_kwargs):
                return None

            def _normalize_python_actions(self, value):
                return value

            def _compact_action_result(self, value):
                return value

            def _action_guard_hook(
                self,
                grid,
                action_name,
                action_data,
                level=None,
                remaining=None,
            ):
                return None

        status = install(
            FakeAgent,
            config=RuntimeConfig(first_action_guard=False),
            strict=True,
        )
        self.assertTrue(status["installed"])
        agent = FakeAgent()
        agent._last_step_summary = {
            "executed_count": 1,
            "executed_actions": ["UP"],
            "board_changed": False,
            "gameplay_changed": False,
            "end_action_num": 1,
            "level": 1,
        }
        blocked, detail = agent._action_guard_hook(
            [[0]],
            "ACTION1",
            {},
            level=1,
            remaining=[],
        )
        self.assertTrue(blocked)
        self.assertIn("reversible one-step latch", detail)
        self.assertIsNone(
            agent._action_guard_hook(
                [[0]],
                "ACTION1",
                {},
                level=1,
                remaining=[],
            )
        )

    def test_phase_failure_guard_is_visible_and_overridable(self) -> None:
        class FakeAgent:
            def analyze(self, *_args, **_kwargs):
                return None

            def _normalize_python_actions(self, value):
                return value

            def _compact_action_result(self, value):
                return value

            def _action_guard_hook(
                self,
                grid,
                action_name,
                action_data,
                level=None,
                remaining=None,
            ):
                return None

        status = install(
            FakeAgent,
            config=RuntimeConfig(
                immediate_repeat_latch=False,
                phase_failure_guard=True,
                first_action_guard=False,
            ),
            strict=True,
        )
        self.assertTrue(status["installed"])
        agent = FakeAgent()
        agent._last_step_summary = {}
        grid = [[0] * 8 for _ in range(8)]
        controller = RuntimeController(agent._runtime_postprocess_config)
        agent._runtime_postprocess = controller
        controller.phase_failures[
            phase_failure_key(grid, 1, "UP", ())
        ] = 1
        blocked, detail = agent._action_guard_hook(
            grid,
            "ACTION1",
            {},
            level=1,
            remaining=[],
        )
        self.assertTrue(blocked)
        self.assertIn("phase-aware failure memory", detail)
        self.assertIsNone(
            agent._action_guard_hook(
                grid,
                "ACTION1",
                {},
                level=1,
                remaining=[],
            )
        )

    def test_concurrent_status_writes_do_not_race(self) -> None:
        class FakeAgent:
            def analyze(self, *_args, **_kwargs):
                return None

            def _normalize_python_actions(self, value):
                return value

            def _compact_action_result(self, value):
                return value

            def _action_guard_hook(
                self,
                grid,
                action_name,
                action_data,
                level=None,
                remaining=None,
            ):
                return None

        with tempfile.TemporaryDirectory() as directory:
            status_path = Path(directory) / "runtime_status.json"
            install(
                FakeAgent,
                config=RuntimeConfig(first_action_guard=False),
                strict=True,
                status_path=status_path,
            )
            agents = [FakeAgent() for _ in range(16)]
            for index, agent in enumerate(agents):
                agent._last_step_summary = {
                    "executed_count": 1,
                    "executed_actions": ["UP"],
                    "gameplay_changed": True,
                    "end_action_num": index + 1,
                    "level": 1,
                }

            def persist(agent):
                for _ in range(32):
                    agent._normalize_python_actions(["UP"])

            with concurrent.futures.ThreadPoolExecutor(
                max_workers=16
            ) as executor:
                list(executor.map(persist, agents))

            payload = json.loads(status_path.read_text(encoding="utf-8"))
            self.assertTrue(payload["installed"])
            self.assertEqual(
                list(status_path.parent.glob("*.tmp")),
                [],
            )

    def test_status_write_failure_does_not_break_action_path(self) -> None:
        class FakeAgent:
            def analyze(self, *_args, **_kwargs):
                return None

            def _normalize_python_actions(self, value):
                return value

            def _compact_action_result(self, value):
                return value

            def _action_guard_hook(
                self,
                grid,
                action_name,
                action_data,
                level=None,
                remaining=None,
            ):
                return None

        with tempfile.TemporaryDirectory() as directory:
            with patch(
                "src.arc3_runtime_postprocess._atomic_write_text",
                side_effect=OSError("simulated disk failure"),
            ):
                status = install(
                    FakeAgent,
                    config=RuntimeConfig(first_action_guard=False),
                    strict=True,
                    status_path=Path(directory) / "status.json",
                )
                self.assertTrue(status["installed"])
                agent = FakeAgent()
                agent._last_step_summary = {"level": 1}
                self.assertEqual(
                    agent._normalize_python_actions(["UP"]),
                    ["UP"],
                )


if __name__ == "__main__":
    unittest.main()
