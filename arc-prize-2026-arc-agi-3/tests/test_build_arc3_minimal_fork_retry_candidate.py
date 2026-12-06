"""Tests for the minimal level-1 fork/retry candidate builder."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.build_arc3_fork_retry_stack_candidate import (
    build_notebook as build_stack_notebook,
)
from src.build_arc3_minimal_fork_retry_candidate import (
    build,
    build_metadata,
    build_notebook,
)
from src.arc3_level1_retry_probe import (
    HypothesisProbeController,
    ProbeConfig,
)


def source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else str(value)


class MinimalForkRetryBuilderTests(unittest.TestCase):
    def test_explicit_thresholds_and_disabled_branches(self) -> None:
        notebook = build_notebook()
        text = "\n".join(source(cell) for cell in notebook["cells"])
        for marker in (
            'setdefault("ARC3_HP_EARLY_FORK_ACTIONS", "8")',
            'setdefault("ARC3_HP_LEVEL1_RETRY_ACTIONS", "140")',
            'setdefault("ARC3_HP_CONTEXT_DRAIN", "0")',
            'setdefault("ARC3_HP_CYCLE_TRIGGER", "0")',
            'setdefault("ARC3_HP_ACTION_EFFECTS", "0")',
            'setdefault("ARC3_HP_EVIDENCE", "0")',
            'setdefault("ARC3_HP_CARRY_CHECKPOINT", "1")',
            'setdefault("ARC3_HP_PROBE_FEEDBACK", "1")',
            'setdefault("ARC3_HP_MAX_PROMPT_CHARS", "3500")',
            'setdefault("ARC3_HP_MAX_CARRY_CHARS", "250")',
        ):
            self.assertIn(marker, text)

    def test_only_title_and_activation_change_from_stack(self) -> None:
        stack = build_stack_notebook()
        candidate = build_notebook()
        self.assertEqual(len(stack["cells"]), len(candidate["cells"]))
        changed = [
            index
            for index, (left, right) in enumerate(
                zip(stack["cells"], candidate["cells"], strict=True)
            )
            if source(left) != source(right)
        ]
        self.assertEqual(len(changed), 2)

    def test_metadata_points_to_minimal_kernel(self) -> None:
        metadata = build_metadata()
        self.assertEqual(
            metadata["id"],
            "intoxicatinglips/arc3-franzen-minimal-level1-fork-retry",
        )
        self.assertEqual(
            metadata["code_file"],
            "candidate_duck_memory_fork_retry_minimal.ipynb",
        )

    def test_manifest_defaults_parse_to_intended_runtime_config(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            manifest = build(Path(directory) / "candidate")
        config = ProbeConfig.from_env(manifest["default_switches"])
        self.assertTrue(config.enabled)
        self.assertTrue(config.early_fork_enabled)
        self.assertEqual(config.early_fork_actions, 8)
        self.assertTrue(config.early_fork_retry_after_failure)
        self.assertTrue(config.level1_retry_enabled)
        self.assertEqual(config.level1_retry_actions, 140)
        self.assertFalse(config.context_drain_enabled)
        self.assertFalse(config.cycle_trigger_enabled)
        self.assertFalse(config.action_effects_enabled)
        self.assertFalse(config.repeat_guard_enabled)
        self.assertFalse(config.evidence_enabled)
        self.assertGreaterEqual(config.no_progress_actions, 1_000_000_000)

    def test_runtime_timeline_is_8_then_140(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            manifest = build(Path(directory) / "candidate")
        controller = HypothesisProbeController(
            ProbeConfig.from_env(manifest["default_switches"])
        )
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 7, "level": 1}
            )
        )
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 8, "level": 1}
            ),
            "early_fork",
        )
        controller.check_actions(["UP"])
        controller.record_probe_observation({"effect": "noop"})
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 9, "level": 1}
            ),
            "early_fork_retry",
        )
        controller.check_actions(["LEFT"])
        controller.record_probe_observation({"effect": "local_change"})
        self.assertIsNone(
            controller.before_turn(
                {"end_action_num": 139, "level": 1}
            )
        )
        self.assertEqual(
            controller.before_turn(
                {"end_action_num": 140, "level": 1}
            ),
            "level1_retry",
        )
        controller.check_actions(["RESET"])
        self.assertTrue(controller.level1_retry_reset_executed)
        self.assertIsNone(
            controller.before_turn(
                {
                    "end_action_num": 141,
                    "level": 1,
                    "executed_actions": ["RESET"],
                }
            )
        )


if __name__ == "__main__":
    unittest.main()
