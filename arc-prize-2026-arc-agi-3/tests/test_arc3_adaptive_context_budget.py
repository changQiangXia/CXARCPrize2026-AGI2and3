"""Tests for bounded per-agent ARC3 context and image budgets."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.arc3_adaptive_context_budget import (
    AdaptiveContextConfig,
    AdaptiveContextController,
    install,
)
from src.arc3_composite_circuit_breaker import (
    capture_methods,
    install as install_breaker,
)


class AdaptiveContextControllerTests(unittest.TestCase):
    def config(self) -> AdaptiveContextConfig:
        return AdaptiveContextConfig(
            min_budget_tokens=64_000,
            max_budget_tokens=100_000,
            initial_budget_tokens=80_000,
            step_tokens=8_000,
            adjust_interval_turns=1,
            progress_token_horizon=20_000,
            progress_turn_horizon=2,
        )

    def test_budget_is_bounded_and_hysteretic(self) -> None:
        controller = AdaptiveContextController(self.config())
        budget, _ = controller.prepare_trim(96_000)
        self.assertEqual(budget, 100_000)
        controller.record_trim()
        for _ in range(3):
            controller.observe_turn(
                generated_tokens=1_000,
                elapsed_seconds=10.0,
                level=1,
                level_transition=False,
                action_num=1,
            )
        self.assertGreaterEqual(controller.budget_tokens, 64_000)
        self.assertLessEqual(controller.budget_tokens, 100_000)
        status = controller.status()
        self.assertEqual(status["trim_events"], 1)
        self.assertEqual(status["config"]["max_budget_tokens"], 100_000)

    def test_level_progress_restores_budget_and_image(self) -> None:
        controller = AdaptiveContextController(self.config())
        controller.budget_tokens = 64_000
        controller.image_scale = 4
        controller.observe_turn(
            generated_tokens=5_000,
            elapsed_seconds=20.0,
            level=2,
            level_transition=True,
            action_num=20,
        )
        self.assertEqual(controller.budget_tokens, 72_000)
        self.assertEqual(controller.image_scale, 6)

    def test_slow_throughput_reduces_context_but_never_below_floor(self) -> None:
        controller = AdaptiveContextController(self.config())
        controller.ema_tps = 100.0
        controller.budget_tokens = 72_000
        controller.observe_turn(
            generated_tokens=100,
            elapsed_seconds=10.0,
            level=1,
            level_transition=False,
            action_num=3,
        )
        self.assertEqual(controller.budget_tokens, 64_000)
        controller.observe_turn(
            generated_tokens=110,
            elapsed_seconds=10.0,
            level=1,
            level_transition=False,
            action_num=3,
        )
        self.assertEqual(controller.budget_tokens, 64_000)

    def test_low_cache_hit_blocks_slow_throughput_shrink(self) -> None:
        config = self.config()
        config = AdaptiveContextConfig(
            **{
                **config.__dict__,
                "cache_hit_low": 0.50,
                "cache_hit_healthy": 0.70,
            }
        )
        controller = AdaptiveContextController(config)
        controller.budget_tokens = 72_000
        controller.ema_tps = 100.0
        controller.observe_usage(prompt_tokens=50_000, cached_tokens=2_000)
        self.assertLess(controller.cache_hit_ema or 0.0, 0.50)
        controller.observe_turn(
            generated_tokens=100,
            elapsed_seconds=10.0,
            level=1,
            level_transition=False,
            action_num=3,
        )
        self.assertEqual(controller.budget_tokens, 72_000)

    def test_image_share_signal_reduces_scale_with_level_bound(self) -> None:
        config = AdaptiveContextConfig(
            min_budget_tokens=64_000,
            max_budget_tokens=100_000,
            initial_budget_tokens=80_000,
            step_tokens=8_000,
            adjust_interval_turns=1,
            image_share_high=0.17,
            image_share_low=0.10,
            image_downgrades_per_level=2,
        )
        controller = AdaptiveContextController(config)
        controller.budget_tokens = 100_000
        for _ in range(4):
            controller.observe_prompt(
                prompt_tokens=100_000,
                image_tokens=20_000,
            )
        self.assertEqual(controller.image_scale, 6)
        self.assertEqual(controller.image_downgrades_since_progress, 2)
        controller.observe_turn(
            generated_tokens=1_000,
            elapsed_seconds=10.0,
            level=2,
            level_transition=True,
            action_num=20,
        )
        self.assertEqual(controller.image_downgrades_since_progress, 0)
        self.assertEqual(controller.image_scale, 8)

    def test_low_image_share_can_restore_scale(self) -> None:
        controller = AdaptiveContextController(self.config())
        controller.image_scale = 4
        controller.budget_tokens = 100_000
        changed = controller.observe_prompt(
            prompt_tokens=50_000,
            image_tokens=2_000,
        )
        self.assertTrue(changed)
        self.assertEqual(controller.image_scale, 6)

    def test_image_restore_has_cooldown_after_downgrade(self) -> None:
        config = AdaptiveContextConfig(
            min_budget_tokens=64_000,
            max_budget_tokens=100_000,
            initial_budget_tokens=80_000,
            step_tokens=8_000,
            adjust_interval_turns=1,
            image_share_high=0.17,
            image_share_low=0.10,
            image_high_share_turns=1,
            image_downgrades_per_level=2,
            image_restore_cooldown_turns=4,
        )
        controller = AdaptiveContextController(config)
        controller.budget_tokens = 100_000
        controller.observe_prompt(
            prompt_tokens=100_000,
            image_tokens=20_000,
        )
        self.assertEqual(controller.image_scale, 8)
        self.assertFalse(
            controller.observe_prompt(
                prompt_tokens=50_000,
                image_tokens=2_000,
            )
        )
        self.assertEqual(controller.image_scale, 8)
        for _ in range(4):
            controller.observe_turn(
                generated_tokens=1_000,
                elapsed_seconds=10.0,
                level=1,
                level_transition=False,
                action_num=1,
            )
        self.assertTrue(
            controller.observe_prompt(
                prompt_tokens=50_000,
                image_tokens=2_000,
            )
        )
        self.assertEqual(controller.image_scale, 10)

    def test_budget_changes_are_capped_per_level(self) -> None:
        config = AdaptiveContextConfig(
            min_budget_tokens=64_000,
            max_budget_tokens=100_000,
            initial_budget_tokens=80_000,
            step_tokens=4_000,
            adjust_interval_turns=1,
            max_budget_changes_per_level=2,
        )
        controller = AdaptiveContextController(config)
        self.assertTrue(
            controller._set_budget(84_000, "change_one", force=True)
        )
        self.assertTrue(
            controller._set_budget(88_000, "change_two", force=True)
        )
        self.assertFalse(
            controller._set_budget(92_000, "change_three", force=True)
        )
        self.assertEqual(controller.budget_tokens, 88_000)
        self.assertEqual(controller.budget_changes_since_progress, 2)
        self.assertTrue(
            controller._set_budget(
                92_000,
                "level_progress_keep_context",
                force=True,
            )
        )
        self.assertEqual(controller.budget_changes_since_progress, 0)


class AdaptiveContextInstallTests(unittest.TestCase):
    def test_install_wraps_agent_and_writes_telemetry(self) -> None:
        fake_agent_module = SimpleNamespace(
            _context_drain_tokens=lambda: 58_368,
        )

        class FakeToolAgent:
            def __init__(self) -> None:
                self._context_budget_tokens = 100_000
                self._session_runtime_dir = None
                self._session_generated_tokens = 0
                self._last_step_summary = None
                self._diag_name = "g01"

            def _ensure_session(self, state_path: Path) -> None:
                self._session_runtime_dir = state_path.parent

            def _estimate_request_input_tokens(self, messages, *, tools=None):
                return sum(
                    len(str(message.get("content", "")))
                    for message in messages
                )

            def _trim_messages_for_context(
                self,
                messages,
                *,
                tools=None,
                preserve_recent=1,
                extra_safety_tokens=0,
                force_drain=False,
            ):
                self.seen_drain_tokens = (
                    fake_agent_module._context_drain_tokens()
                )
                if len(messages) > 8:
                    self._note_history_evicted()
                    return messages[:1] + messages[-7:]
                return list(messages)

            def _note_history_evicted(self) -> None:
                self._evicted = True

            def _accumulate_usage_tokens(
                self,
                usage,
                *,
                count_toward_turn=True,
            ) -> None:
                self._session_generated_tokens += int(
                    usage.get("completion_tokens", 0)
                )

            def analyze(self, state_path: Path):
                self._session_generated_tokens += 1_000
                self._last_step_summary = {
                    "level": 1,
                    "end_action_num": 1,
                    "level_transition": False,
                }
                return "ok"

        vision = SimpleNamespace(current_grid_image_upscale=lambda: 10)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = AdaptiveContextConfig(
                min_budget_tokens=64_000,
                max_budget_tokens=100_000,
                initial_budget_tokens=80_000,
                step_tokens=8_000,
                adjust_interval_turns=1,
            )
            status = install(
                FakeToolAgent,
                vision,
                base_budget_tokens=100_000,
                telemetry_dir=root / "telemetry",
                status_path=root / "status.json",
                config=config,
                tool_agent_module=fake_agent_module,
            )
            self.assertTrue(status["installed"])
            agent = FakeToolAgent()
            state = root / "game" / "state.json"
            self.assertEqual(agent.analyze(state), "ok")
            messages = [
                {"role": "system", "content": "system"},
                *[
                    {"role": "user", "content": "x" * 20}
                    for _ in range(12)
                ],
            ]
            self.assertLessEqual(
                len(agent._trim_messages_for_context(messages)),
                8,
            )
            self.assertEqual(vision.current_grid_image_upscale(), 10)
            self.assertGreaterEqual(agent.seen_drain_tokens, 24_576)
            self.assertLessEqual(agent.seen_drain_tokens, 58_368)
            self.assertTrue(status["dynamic_drain_patched"])
            agent._accumulate_usage_tokens(
                {
                    "prompt_tokens": 10_000,
                    "cached_tokens": 4_000,
                    "completion_tokens": 100,
                }
            )
            self.assertAlmostEqual(
                agent._arc3_adaptive_budget.cache_hit_ema,
                0.4,
            )
            self.assertTrue((root / "status.json").is_file())
            telemetry_files = list((root / "telemetry").glob("*.jsonl"))
            self.assertTrue(telemetry_files)
            record = json.loads(
                telemetry_files[0].read_text(encoding="utf-8").splitlines()[0]
            )
            self.assertIn("budget_tokens", record)
            self.assertIn("image_scale", record)

    def test_install_is_fail_open_when_hooks_are_missing(self) -> None:
        class BrokenAgent:
            pass

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = install(
                BrokenAgent,
                SimpleNamespace(),
                base_budget_tokens=100_000,
                telemetry_dir=root / "telemetry",
                status_path=root / "status.json",
            )
        self.assertFalse(result["installed"])
        self.assertIn("missing_hooks", result["reason"])

    def test_disabled_config_does_not_patch(self) -> None:
        class Agent:
            pass

        with patch.dict(
            "os.environ",
            {"ARC3_ADAPTIVE_CONTEXT_BUDGET": "0"},
            clear=False,
        ):
            with tempfile.TemporaryDirectory() as temporary:
                result = install(
                    Agent,
                    SimpleNamespace(),
                    base_budget_tokens=100_000,
                    telemetry_dir=Path(temporary) / "telemetry",
                    status_path=Path(temporary) / "status.json",
                )
        self.assertFalse(result["installed"])
        self.assertEqual(result["reason"], "disabled_by_config")
        self.assertFalse(hasattr(Agent, "_arc3_adaptive_context_installed"))

    def test_circuit_breaker_fallback_retains_adaptive_context(self) -> None:
        class FakeToolAgent:
            def __init__(self) -> None:
                self._context_budget_tokens = 100_000
                self._session_runtime_dir = Path("/tmp/fake")
                self._session_generated_tokens = 0
                self._last_step_summary = None
                self._diag_name = "g-breaker"
                self.analyze_calls = 0

            def _ensure_session(self, state_path: Path) -> None:
                self._session_runtime_dir = state_path.parent

            def _estimate_request_input_tokens(self, messages, *, tools=None):
                return 1

            def _trim_messages_for_context(self, messages, **kwargs):
                return list(messages)

            def _note_history_evicted(self) -> None:
                self._evicted = True

            def _build_user_prompt(self, *args, **kwargs):
                return "base"

            def analyze(self, state_path: Path):
                self.analyze_calls += 1
                self._last_step_summary = {
                    "level": 1,
                    "end_action_num": 1,
                    "level_transition": False,
                }
                return "fallback-ok"

        with patch.dict(os.environ, {}, clear=False):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                adaptive_status = install(
                    FakeToolAgent,
                    SimpleNamespace(current_grid_image_upscale=lambda: 10),
                    base_budget_tokens=100_000,
                    telemetry_dir=root / "telemetry",
                    status_path=root / "adaptive.json",
                    config=AdaptiveContextConfig(
                        min_budget_tokens=64_000,
                        max_budget_tokens=100_000,
                        initial_budget_tokens=80_000,
                        step_tokens=8_000,
                        adjust_interval_turns=1,
                    ),
                )
                self.assertTrue(adaptive_status["installed"])
                captured = capture_methods(FakeToolAgent)

                def failing_analyze(self, state_path):
                    raise RuntimeError("optional layer failed")

                FakeToolAgent.analyze = failing_analyze
                breaker_status = install_breaker(
                    FakeToolAgent,
                    captured,
                    status_path=root / "breaker.json",
                )
                self.assertTrue(breaker_status["installed"])
                result = FakeToolAgent().analyze(root / "game" / "state.json")
                self.assertEqual(result, "fallback-ok")
                self.assertTrue(
                    getattr(
                        FakeToolAgent,
                        "_arc3_composite_circuit_breaker_active",
                    )
                )
                self.assertTrue(
                    getattr(FakeToolAgent, "_arc3_adaptive_context_installed")
                )


if __name__ == "__main__":
    unittest.main()
