"""Tests for the cache-safe solved-level memory layer."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from src.solved_level_memory import (
    FOOTER,
    HEADER,
    MemoryConfig,
    extract_rule,
    install_solved_level_memory,
    level_actions,
    render_memory,
)


class SolvedLevelMemoryTests(unittest.TestCase):
    def test_level_actions_keep_only_winning_attempt(self) -> None:
        entries = [
            SimpleNamespace(action="UP", frame=SimpleNamespace(level=1)),
            SimpleNamespace(action="LEFT", frame=SimpleNamespace(level=1)),
            SimpleNamespace(action="RESET", frame=SimpleNamespace(level=1)),
            SimpleNamespace(action="DOWN", frame=SimpleNamespace(level=1)),
            SimpleNamespace(action="RIGHT", frame=SimpleNamespace(level=2)),
        ]
        self.assertEqual(level_actions(entries, 1), ["DOWN", "RIGHT"])

    def test_rule_parser_and_memory_cap(self) -> None:
        text = (
            "Rule for level 2: Move each blue block to the matching door; "
            "the red counter determines the order."
        )
        self.assertIn("matching door", extract_rule(text, 2) or "")
        records = [
            {
                "level": 1,
                "n_actions": 100,
                "actions": ["A"] * 50,
                "reasoning": "R" * 1200,
                "rule": "Rule one",
            },
            {
                "level": 2,
                "n_actions": 20,
                "actions": ["B"] * 10,
                "reasoning": "S" * 1200,
                "rule": "Rule two",
            },
        ]
        config = MemoryConfig(
            max_actions=5,
            reasoning_chars=100,
            rule_chars=30,
            full_levels=1,
            max_block_chars=2_000,
        )
        block = render_memory(records, config)
        self.assertTrue(block.startswith(HEADER))
        self.assertTrue(block.endswith(FOOTER))
        self.assertLessEqual(len(block), config.max_block_chars)
        self.assertIn("15 earlier omitted", block)
        self.assertNotIn("R" * 101, block)

    def test_zero_action_cap_and_many_levels_stay_bounded(self) -> None:
        records = [
            {
                "level": level,
                "n_actions": 100 + level,
                "actions": ["UP", "DOWN"] * 20,
                "reasoning": "reason " * 200,
                "rule": "verified rule " * 50,
            }
            for level in range(1, 11)
        ]
        zero = render_memory(
            records[:1],
            MemoryConfig(max_actions=0, full_levels=1),
        )
        self.assertIn("none recorded", zero)
        many = render_memory(
            records,
            MemoryConfig(max_block_chars=3_000),
        )
        self.assertLessEqual(len(many), 3_000)
        self.assertTrue(many.endswith(FOOTER))

    def test_install_is_fail_open_and_cache_safe(self) -> None:
        class ToolAgent:
            def analyze(self, state_path, *args, **kwargs):
                return "analyzed"

            def _build_user_prompt(self, *args, **kwargs):
                return "base prompt"

            def _note_history_evicted(self):
                self.evicted = True

            def _trim_messages_for_context(self, messages, *args, **kwargs):
                return messages[:1]

        entries = [
            SimpleNamespace(action="UP", frame=SimpleNamespace(level=1)),
            SimpleNamespace(action="RIGHT", frame=SimpleNamespace(level=2)),
        ]
        status = install_solved_level_memory(
            ToolAgent,
            lambda _: (None, entries),
            config=MemoryConfig(),
            strict=True,
        )
        self.assertTrue(status["installed"])
        agent = ToolAgent()
        agent._system_prompt = "system"
        agent._history_messages = [
            {
                "role": "assistant",
                "reasoning_content": (
                    "Rule for level 1: Move right until the blue door "
                    "opens and then step onto it."
                ),
            }
        ]
        agent._last_step_summary = {"level": 2}
        with tempfile.TemporaryDirectory() as temp:
            result = agent.analyze(Path(temp) / "state.pkl")
            first_prompt = agent._build_user_prompt()
            agent.analyze(Path(temp) / "state.pkl")
        self.assertEqual(result, "analyzed")
        self.assertEqual(agent._slm_levels[0]["level"], 1)
        self.assertIn("Rule for level 1", first_prompt)
        self.assertIn("blue door", agent._slm_levels[0]["rule"])
        self.assertNotIn("Before your tool call", agent._build_user_prompt())
        self.assertEqual(
            agent._trim_messages_for_context(
                [{"role": "system", "content": "system"}]
            ),
            [{"role": "system", "content": "system"}],
        )
        agent._note_history_evicted()
        self.assertIn(HEADER, agent._system_prompt)
        self.assertIn(HEADER, agent._slm_block_text)

    def test_missing_hooks_do_not_crash_runtime(self) -> None:
        class Broken:
            pass

        status = install_solved_level_memory(
            Broken,
            lambda _: (None, []),
            config=MemoryConfig(),
            strict=False,
        )
        self.assertFalse(status["installed"])
        self.assertIn("missing_hooks", status["reason"])
        with self.assertRaises(RuntimeError):
            install_solved_level_memory(
                Broken,
                lambda _: (None, []),
                config=MemoryConfig(),
                strict=True,
            )

    def test_disabled_control_leaves_methods_untouched(self) -> None:
        class ToolAgent:
            def analyze(self):
                return "analyze"

            def _build_user_prompt(self):
                return "prompt"

            def _note_history_evicted(self):
                return None

            def _trim_messages_for_context(self, messages):
                return messages

        before = {
            name: getattr(ToolAgent, name)
            for name in (
                "analyze",
                "_build_user_prompt",
                "_note_history_evicted",
                "_trim_messages_for_context",
            )
        }
        result = install_solved_level_memory(
            ToolAgent,
            lambda _: (None, []),
            config=MemoryConfig(enabled=False),
        )
        self.assertFalse(result["installed"])
        self.assertFalse(result["enabled"])
        for name, function in before.items():
            self.assertIs(getattr(ToolAgent, name), function)

    def test_invalid_numeric_environment_falls_back_to_defaults(self) -> None:
        config = MemoryConfig.from_env(
            {
                "ARC3_SLM_MAX_ACTIONS": "bad",
                "ARC3_SLM_MAX_BLOCK_CHARS": "-1",
            }
        )
        self.assertEqual(config.max_actions, 30)
        self.assertEqual(config.max_block_chars, 1_000)


if __name__ == "__main__":
    unittest.main()
