"""Tests for the trigger-only ARC3 hypothesis probe controller."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from src.arc3_hypothesis_probe import (
    FOOTER,
    HEADER,
    HypothesisProbeController,
    ProbeConfig,
    ProbeConstraintError,
    _action_signature,
    install_hypothesis_probe,
    parse_checkpoint_text,
    render_probe_prompt,
    summarize_action_pattern,
    simulate_level_trigger_count,
)


class HypothesisProbeControllerTests(unittest.TestCase):
    def test_no_progress_checkpoint_allows_one_action_for_the_turn(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(
                no_progress_actions=120,
                repeat_actions=180,
                max_probes_per_level=2,
            )
        )
        self.assertIsNone(controller.before_turn(None))
        reason = controller.before_turn(
            {"end_action_num": 121, "level": 1}
        )
        self.assertEqual(reason, "no_progress")
        with self.assertRaises(ProbeConstraintError):
            controller.check_actions(["UP", "DOWN"])
        controller.check_actions(["UP"])
        with self.assertRaises(ProbeConstraintError):
            controller.check_actions(["LEFT"])

    def test_repeat_and_level_transition_reset_threshold(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(
                no_progress_actions=120,
                repeat_actions=180,
                max_probes_per_level=2,
            )
        )
        self.assertEqual(
            controller.before_turn({"end_action_num": 120, "level": 1}),
            "no_progress",
        )
        self.assertIsNone(
            controller.before_turn({"end_action_num": 299, "level": 1})
        )
        self.assertEqual(
            controller.before_turn({"end_action_num": 300, "level": 1}),
            "no_progress",
        )
        self.assertIsNone(
            controller.before_turn({"end_action_num": 500, "level": 1})
        )
        self.assertIsNone(
            controller.before_turn(
                {
                    "end_action_num": 501,
                    "level": 2,
                    "level_transition": True,
                }
            )
        )
        self.assertEqual(
            controller.before_turn({"end_action_num": 621, "level": 2}),
            "no_progress",
        )

    def test_context_drain_has_priority(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(no_progress_actions=20)
        )
        controller.note_context_drain()
        reason = controller.before_turn(
            {"end_action_num": 30, "level": 1}
        )
        self.assertEqual(reason, "context_drain")
        self.assertFalse(controller.context_drain_pending)

    def test_prompt_is_bounded_and_requires_one_action(self) -> None:
        text = render_probe_prompt(
            "no_progress",
            ProbeConfig(max_prompt_chars=900),
        )
        self.assertLessEqual(len(text), 900)
        self.assertIn("exactly ONE environment action", text)
        self.assertIn("Alternative", text)

    def test_worst_case_carry_and_evidence_keep_footer(self) -> None:
        previous = {
            "goal_hypothesis": "g" * 250,
            "alternative_hypothesis": "a" * 250,
            "expected_observation": "e" * 250,
            "discriminating_action": "d" * 250,
        }
        text = render_probe_prompt(
            "no_progress",
            ProbeConfig(max_prompt_chars=3_500),
            previous=previous,
            evidence="v" * 1_593,
        )
        self.assertLessEqual(len(text), 3_500)
        self.assertTrue(text.endswith(FOOTER))

    def test_checkpoint_capture_is_carried_to_next_probe(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(no_progress_actions=10, repeat_actions=10)
        )
        self.assertEqual(
            controller.before_turn({"end_action_num": 10, "level": 1}),
            "no_progress",
        )
        captured = controller.capture_checkpoint_text(
            "Goal hypothesis: collect every red token.\n"
            "Alternative hypothesis: click the blue switch first.\n"
            "Expected observation: the red counter decreases.\n"
            "Discriminating action: click the blue switch."
        )
        self.assertTrue(captured)
        self.assertEqual(
            controller.last_checkpoint["goal_hypothesis"],
            "collect every red token.",
        )
        self.assertEqual(
            controller.before_turn({"end_action_num": 20, "level": 1}),
            "no_progress",
        )
        prompt = controller.render_prompt("no_progress")
        self.assertIn("Previous checkpoint record", prompt)
        self.assertIn("collect every red token", prompt)
        self.assertEqual(controller.status.carry_prompts_injected, 1)

    def test_probe_feedback_attaches_observed_transition(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(no_progress_actions=10, repeat_actions=10)
        )
        self.assertEqual(
            controller.before_turn({"end_action_num": 10, "level": 1}),
            "no_progress",
        )
        controller.capture_checkpoint_text(
            "Goal hypothesis: move upward.\n"
            "Alternative hypothesis: press space.\n"
            "Expected observation: the player moves.\n"
            "Discriminating action: UP."
        )
        controller.check_actions(["UP"])
        controller.record_probe_observation({"effect": "noop"})
        self.assertEqual(
            controller.last_checkpoint["last_probe_result"],
            "noop",
        )
        self.assertEqual(controller.status.probe_noops, 1)
        self.assertEqual(
            controller.before_turn({"end_action_num": 20, "level": 1}),
            "no_progress",
        )
        prompt = controller.render_prompt("no_progress")
        self.assertIn("Last probe result: UP -> noop", prompt)
        self.assertEqual(controller.status.probe_feedback_injected, 1)

    def test_click_continuation_metrics_track_exposure_and_effect(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(no_progress_actions=10)
        )
        self.assertEqual(
            controller.before_turn({"end_action_num": 10, "level": 1}),
            "no_progress",
        )
        controller.set_evidence(
            "click evidence",
            {
                "border_only": False,
                "cycle_period": 0,
                "probe_candidates": {
                    "coordinate_probe_reasons": {
                        "3,5": "repeat click target",
                    }
                },
                "action_effects": {
                    "click_continuation": {
                        "action": "MOUSE(row=3,col=5)",
                        "source_click": "MOUSE(row=3,col=4)",
                    }
                },
            },
        )
        controller.check_actions(
            [{"action": "MOUSE", "row": 3, "col": 5}]
        )
        controller.record_probe_observation(
            {"effect": "local_change"}
        )
        self.assertEqual(
            controller.status.click_continuations_exposed,
            1,
        )
        self.assertEqual(
            controller.status.click_continuation_actions,
            1,
        )
        self.assertEqual(
            controller.status.click_continuation_effective,
            1,
        )
        self.assertEqual(
            controller.status.click_continuation_noops,
            0,
        )

    def test_checkpoint_parser_accepts_numbered_labels(self) -> None:
        record = parse_checkpoint_text(
            "1. Goal hypothesis: open the gate.\n"
            "2. Alternative hypothesis: move the box.\n"
            "3. Expected observation: the gate changes color.\n"
            "4. Discriminating action: press SPACE.",
            ProbeConfig(),
        )
        self.assertEqual(record["goal_hypothesis"], "open the gate.")
        self.assertEqual(
            record["discriminating_action"],
            "press SPACE.",
        )

    def test_checkpoint_parser_accepts_bullets_and_bold_labels(self) -> None:
        record = parse_checkpoint_text(
            "- **Goal hypothesis:** collect the keys.\n"
            "* __Alternative hypothesis:__ move the gate.\n"
            "**Expected observation:** the HUD counter changes.\n"
            "- **Discriminating action:** press SPACE.",
            ProbeConfig(),
        )
        self.assertEqual(
            record["goal_hypothesis"],
            "collect the keys.",
        )
        self.assertEqual(
            record["alternative_hypothesis"],
            "move the gate.",
        )

    def test_status_artifact_tracks_blocked_batch(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "probe_status.json"
            controller = HypothesisProbeController(
                ProbeConfig(no_progress_actions=10),
                status_path=path,
            )
            self.assertEqual(
                controller.before_turn({"end_action_num": 10, "level": 1}),
                "no_progress",
            )
            with self.assertRaises(ProbeConstraintError):
                controller.check_actions(["UP", "DOWN"])
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["metrics"]["triggers"], 1)
            self.assertEqual(payload["metrics"]["blocked_batch_calls"], 1)

    def test_cycle_guard_blocks_then_allows_explicit_override(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(no_progress_actions=10)
        )
        self.assertEqual(
            controller.before_turn(
                {
                    "end_action_num": 10,
                    "level": 1,
                    "executed_actions": ["RIGHT"],
                }
            ),
            "no_progress",
        )
        controller.set_evidence(
            "border only",
            {"border_only": True, "cycle_period": 0},
        )
        with self.assertRaises(ProbeConstraintError):
            controller.check_actions(["RIGHT"])
        controller.check_actions(["RIGHT"])
        self.assertEqual(controller.status.repeat_guard_blocks, 1)
        self.assertEqual(controller.status.repeat_guard_overrides, 1)

    def test_cycle_guard_allows_different_action_without_block(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(no_progress_actions=10)
        )
        controller.before_turn(
            {
                "end_action_num": 10,
                "level": 1,
                "executed_actions": ["MOUSE(row=5, col=7)"],
            }
        )
        controller.set_evidence(
            "cycle",
            {"border_only": False, "cycle_period": 2},
        )
        controller.check_actions(
            [{"action": "MOUSE", "row": 8, "col": 9}]
        )
        self.assertEqual(controller.status.repeat_guard_blocks, 0)

    def test_persistent_cycle_triggers_after_repeated_confirmation(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(
                no_progress_actions=1_000,
                cycle_min_actions=8,
                cycle_confirmations=4,
            )
        )
        for action_num in (8, 9, 10):
            self.assertIsNone(
                controller.before_turn(
                    {"end_action_num": action_num, "level": 1},
                    cycle_period=2,
                )
            )
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 11, "level": 1},
                cycle_period=2,
            ),
            "cycle",
        )
        self.assertEqual(controller.status.cycle_triggers, 1)
        self.assertEqual(controller.status.cycle_observations, 4)

    def test_cycle_observation_is_deduplicated_within_an_action_turn(self) -> None:
        controller = HypothesisProbeController(
            ProbeConfig(
                no_progress_actions=1_000,
                cycle_min_actions=8,
                cycle_confirmations=2,
            )
        )
        summary = {"end_action_num": 8, "level": 1}
        self.assertIsNone(controller.before_turn(summary, cycle_period=1))
        self.assertIsNone(controller.before_turn(summary, cycle_period=1))
        self.assertEqual(controller.status.cycle_observations, 1)
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 9, "level": 1},
                cycle_period=1,
            ),
            "cycle",
        )

    def test_level_trigger_simulation_matches_registered_policy(self) -> None:
        result = simulate_level_trigger_count(
            [40, 120, 301],
            levels_completed=2,
            config=ProbeConfig(
                no_progress_actions=120,
                repeat_actions=180,
                max_probes_per_level=2,
            ),
        )
        self.assertEqual(
            result,
            {
                "triggers": 3,
                "on_completed_levels": 1,
                "on_incomplete_levels": 2,
            },
        )

    def test_action_signature_normalizes_mouse_display(self) -> None:
        self.assertEqual(
            _action_signature("MOUSE(row=5, col=7)"),
            "MOUSE(5,7)",
        )
        self.assertEqual(
            _action_signature({"action": "MOUSE", "row": 5, "col": 7}),
            "MOUSE(5,7)",
        )

    def test_action_pattern_detects_repetition_and_low_diversity(self) -> None:
        repeated = summarize_action_pattern(
            ["RIGHT"] * 32,
            window=32,
            max_entropy=0.45,
            min_bigram_repeat=0.70,
        )
        self.assertTrue(repeated["stagnant"])
        self.assertEqual(repeated["normalized_entropy"], 0.0)
        self.assertGreater(repeated["bigram_repeat_fraction"], 0.95)

        varied = summarize_action_pattern(
            ["UP", "DOWN", "LEFT", "RIGHT"] * 8,
            window=32,
            max_entropy=0.45,
            min_bigram_repeat=0.70,
        )
        self.assertFalse(varied["stagnant"])
        self.assertGreater(varied["normalized_entropy"], 0.45)

    def test_adaptive_schedule_only_advances_on_stagnation(self) -> None:
        repeated = HypothesisProbeController(
            ProbeConfig(
                no_progress_actions=120,
                repeat_actions=180,
                adaptive_schedule_enabled=True,
                adaptive_early_actions=60,
            )
        )
        for action_num in range(1, 60):
            self.assertIsNone(
                repeated.before_turn(
                    {"end_action_num": action_num, "level": 1},
                    action_sequence=["RIGHT"] * action_num,
                )
            )
        self.assertEqual(
            repeated.before_turn(
                {"end_action_num": 60, "level": 1},
                action_sequence=["RIGHT"] * 60,
            ),
            "no_progress",
        )
        self.assertEqual(repeated.status.adaptive_early_triggers, 1)
        self.assertEqual(
            repeated.last_no_progress_threshold_source,
            "adaptive_early",
        )

        varied = HypothesisProbeController(
            ProbeConfig(
                no_progress_actions=120,
                repeat_actions=180,
                adaptive_schedule_enabled=True,
                adaptive_early_actions=60,
            )
        )
        cycle = ["UP", "DOWN", "LEFT", "RIGHT"]
        self.assertIsNone(
            varied.before_turn(
                {"end_action_num": 60, "level": 1},
                action_sequence=(cycle * 15),
            )
        )
        self.assertEqual(varied.status.adaptive_deferrals, 1)
        self.assertIsNone(
            varied.before_turn(
                {"end_action_num": 119, "level": 1},
                action_sequence=(cycle * 30)[:119],
            )
        )
        self.assertEqual(
            varied.before_turn(
                {"end_action_num": 120, "level": 1},
                action_sequence=cycle * 30,
            ),
            "no_progress",
        )
        self.assertEqual(
            varied.last_no_progress_threshold_source,
            "fallback",
        )


class HypothesisProbeInstallTests(unittest.TestCase):
    def test_install_wraps_prompt_and_action_constraint(self) -> None:
        class ToolAgent:
            def analyze(self, *args, **kwargs):
                self._history_messages = getattr(
                    self,
                    "_history_messages",
                    [],
                ) + [
                    {
                        "role": "assistant",
                        "reasoning": (
                            "Goal hypothesis: clear the red row.\n"
                            "Alternative hypothesis: activate the switch.\n"
                            "Expected observation: red cells disappear.\n"
                            "Discriminating action: press SPACE."
                        ),
                    }
                ]
                return "analyzed"

            def _ensure_session(self, state_path):
                self.session_path = state_path

            def _build_user_prompt(self, *args, **kwargs):
                return "base prompt"

            def _note_history_evicted(self):
                self.evicted = True

            def _normalize_python_actions(self, value):
                return list(value)

        config = ProbeConfig(no_progress_actions=120)
        status = install_hypothesis_probe(
            ToolAgent,
            config=config,
            strict=True,
        )
        self.assertTrue(status["installed"])
        agent = ToolAgent()
        agent._last_step_summary = None
        self.assertEqual(agent.analyze(), "analyzed")
        self.assertNotIn(HEADER, agent._build_user_prompt())

        agent._last_step_summary = {"end_action_num": 121, "level": 1}
        self.assertEqual(agent.analyze(), "analyzed")
        prompt = agent._build_user_prompt()
        self.assertIn(HEADER, prompt)
        self.assertTrue(prompt.endswith(FOOTER))
        self.assertEqual(
            agent._hip_controller.status.checkpoints_captured,
            1,
        )
        self.assertEqual(agent._normalize_python_actions(["UP"]), ["UP"])
        with self.assertRaises(ProbeConstraintError):
            agent._normalize_python_actions(["DOWN"])

        agent.analyze()
        agent._note_history_evicted()
        agent.analyze()
        self.assertIn(
            "Older context was just removed.",
            agent._build_user_prompt(),
        )

    def test_disabled_install_leaves_methods_untouched(self) -> None:
        class ToolAgent:
            def analyze(self):
                return "analyze"

            def _ensure_session(self, state_path):
                return None

            def _build_user_prompt(self):
                return "prompt"

            def _note_history_evicted(self):
                return None

            def _normalize_python_actions(self, value):
                return value

        before = {
            name: getattr(ToolAgent, name)
            for name in (
                "analyze",
                "_build_user_prompt",
                "_note_history_evicted",
                "_normalize_python_actions",
            )
        }
        result = install_hypothesis_probe(
            ToolAgent,
            config=ProbeConfig(enabled=False),
        )
        self.assertFalse(result["installed"])
        for name, function in before.items():
            self.assertIs(getattr(ToolAgent, name), function)

    def test_instance_level_prompt_override_is_not_bypassed(self) -> None:
        class ToolAgent:
            def __init__(self):
                # Mirrors the system-prior bridge, which binds the prompt
                # method on the instance during construction.
                self._build_user_prompt = self._build_user_prompt
                self._history_messages = []

            def analyze(self, *args, **kwargs):
                self.last_prompt = self._build_user_prompt(
                    1,
                    valid_actions=["UP"],
                )
                return self.last_prompt

            def _ensure_session(self, state_path):
                return None

            def _build_user_prompt(self, *args, **kwargs):
                return "base prompt"

            def _note_history_evicted(self):
                return None

            def _normalize_python_actions(self, value):
                return list(value)

        install_hypothesis_probe(
            ToolAgent,
            config=ProbeConfig(no_progress_actions=10),
            strict=True,
        )
        agent = ToolAgent()
        agent._last_step_summary = {
            "end_action_num": 10,
            "level": 1,
        }
        prompt = agent.analyze()
        self.assertIn(HEADER, prompt)
        self.assertTrue(prompt.endswith(FOOTER))

    def test_runtime_directories_get_separate_metric_files(self) -> None:
        class ToolAgent:
            def _ensure_session(self, state_path):
                if getattr(self, "_runtime", None) != state_path.parent:
                    self._runtime = state_path.parent
                    self._last_step_summary = None

            def analyze(self, state_path, *args, **kwargs):
                return "analyzed"

            def _build_user_prompt(self, *args, **kwargs):
                return "base prompt"

            def _note_history_evicted(self):
                return None

            def _normalize_python_actions(self, value):
                return list(value)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            status_dir = root / "metrics"
            install_hypothesis_probe(
                ToolAgent,
                config=ProbeConfig(no_progress_actions=10),
                strict=True,
                status_dir=status_dir,
            )
            agent = ToolAgent()
            artifacts = root / "artifacts"
            first = artifacts / (
                "game-a-01234567_tool_runtime_state.json"
            )
            agent.analyze(first)
            agent._last_step_summary = {
                "end_action_num": 10,
                "level": 1,
            }
            agent.analyze(first)
            agent._build_user_prompt()
            second = artifacts / (
                "game-b-89abcdef_tool_runtime_state.json"
            )
            agent.analyze(second)
            agent._last_step_summary = {
                "end_action_num": 10,
                "level": 1,
            }
            agent.analyze(second)
            agent._build_user_prompt()
            self.assertEqual(
                {path.name for path in status_dir.glob("*.json")},
                {
                    "game-a-01234567.json",
                    "game-b-89abcdef.json",
                },
            )

    def test_frame_loader_injects_code_derived_evidence(self) -> None:
        class ToolAgent:
            def _ensure_session(self, state_path):
                return None

            def analyze(self, state_path, *args, **kwargs):
                return "analyzed"

            def _build_user_prompt(self, *args, **kwargs):
                return "base prompt"

            def _note_history_evicted(self):
                return None

            def _normalize_python_actions(self, value):
                return list(value)

        before = [[0] * 8 for _ in range(8)]
        after = [row[:] for row in before]
        after[3][4] = 1
        history = [
            SimpleNamespace(
                action="UP",
                frame=SimpleNamespace(grid=before),
            ),
            SimpleNamespace(
                action="DOWN",
                frame=SimpleNamespace(grid=after),
            ),
        ]
        install_hypothesis_probe(
            ToolAgent,
            config=ProbeConfig(no_progress_actions=10),
            strict=True,
            frame_loader=lambda _: (
                SimpleNamespace(grid=after),
                history,
            ),
        )
        agent = ToolAgent()
        agent._last_step_summary = {"end_action_num": 10, "level": 1}
        agent.analyze(
            Path("/tmp/game/state.pkl"),
            valid_actions=["UP", "DOWN", "LEFT"],
        )
        prompt = agent._build_user_prompt()
        self.assertIn("Code-derived visible evidence", prompt)
        self.assertIn("Last transition effect", prompt)
        self.assertIn("Action-effect operator", prompt)
        self.assertIn("`DOWN`x1", prompt)
        self.assertIn("Primary probes (not commands): controls", prompt)
        self.assertNotIn("Probe rank:", prompt)
        self.assertGreater(
            agent._hip_controller.status.evidence_injected,
            0,
        )
        self.assertLessEqual(
            agent._hip_controller.status.max_evidence_chars_seen,
            1_600,
        )

    def test_frame_loader_detects_persistent_cycle_before_no_progress(self) -> None:
        class ToolAgent:
            def _ensure_session(self, state_path):
                return None

            def analyze(self, state_path, *args, **kwargs):
                return "analyzed"

            def _build_user_prompt(self, *args, **kwargs):
                return "base prompt"

            def _note_history_evicted(self):
                return None

            def _normalize_python_actions(self, value):
                return list(value)

        board_a = [[0] * 8 for _ in range(8)]
        board_b = [row[:] for row in board_a]
        board_b[3][4] = 1
        history = [
            SimpleNamespace(action="UP", frame=SimpleNamespace(grid=board_a)),
            SimpleNamespace(action="DOWN", frame=SimpleNamespace(grid=board_b)),
            SimpleNamespace(action="UP", frame=SimpleNamespace(grid=board_a)),
            SimpleNamespace(action="DOWN", frame=SimpleNamespace(grid=board_b)),
        ]
        install_hypothesis_probe(
            ToolAgent,
            config=ProbeConfig(
                no_progress_actions=1_000,
                cycle_min_actions=8,
                cycle_confirmations=4,
            ),
            strict=True,
            frame_loader=lambda _: (
                SimpleNamespace(grid=board_b),
                history,
            ),
        )
        agent = ToolAgent()
        for action_num in (8, 9, 10):
            agent._last_step_summary = {
                "end_action_num": action_num,
                "level": 1,
            }
            agent.analyze(Path("/tmp/game/state.pkl"))
        agent._last_step_summary = {"end_action_num": 11, "level": 1}
        agent.analyze(Path("/tmp/game/state.pkl"))
        prompt = agent._build_user_prompt()
        self.assertIn("stable cycle", prompt)
        self.assertEqual(
            agent._hip_controller.status.cycle_triggers,
            1,
        )

    def test_missing_hooks_are_fail_open_unless_strict(self) -> None:
        class Broken:
            pass

        result = install_hypothesis_probe(Broken, strict=False)
        self.assertFalse(result["installed"])
        self.assertIn("missing_hooks", result["reason"])
        with self.assertRaises(RuntimeError):
            install_hypothesis_probe(Broken, strict=True)

    def test_invalid_environment_values_fall_back(self) -> None:
        config = ProbeConfig.from_env(
            {
                "ARC3_HYPOTHESIS_PROBE": "true",
                "ARC3_HP_NO_PROGRESS_ACTIONS": "bad",
                "ARC3_HP_REPEAT_ACTIONS": "-1",
                "ARC3_HP_MAX_PER_LEVEL": "0",
                "ARC3_HP_MAX_PROMPT_CHARS": "1",
                "ARC3_HP_CYCLE_MIN_ACTIONS": "0",
                "ARC3_HP_CYCLE_CONFIRMATIONS": "bad",
                "ARC3_HP_ACTION_EFFECT_WINDOW": "0",
                "ARC3_HP_MAX_ACTION_EFFECT_CHARS": "bad",
            }
        )
        self.assertTrue(config.enabled)
        self.assertEqual(config.no_progress_actions, 50)
        self.assertEqual(config.repeat_actions, 0)
        self.assertEqual(config.max_probes_per_level, 1)
        self.assertEqual(config.max_prompt_chars, 500)
        self.assertEqual(config.cycle_min_actions, 1)
        self.assertEqual(config.cycle_confirmations, 4)
        self.assertEqual(config.action_effect_window, 2)
        self.assertEqual(config.max_action_effect_chars, 420)


if __name__ == "__main__":
    unittest.main()
