"""Tests for minimal phase-guard matched arms."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.build_arc3_phase_guard_arms import build_arms
from src.arc3_runtime_postprocess import (
    RuntimeConfig,
    RuntimeController,
    install,
    phase_failure_key,
)
from src.validate_arc3_phase_guard_arms import (
    direct_assignments,
    source,
    validate,
)


class PhaseGuardArmTests(unittest.TestCase):
    @staticmethod
    def _runtime_config(arms_dir: Path, arm: str) -> RuntimeConfig:
        notebook = json.loads(
            (arms_dir / arm / f"{arm}.ipynb").read_text(encoding="utf-8")
        )
        phase_cells = [
            cell
            for cell in notebook["cells"]
            if "ARC3_PHASE_GUARD_STATUS" in source(cell)
        ]
        if len(phase_cells) != 1:
            raise AssertionError(f"expected one phase cell for {arm}")
        return RuntimeConfig.from_env(
            direct_assignments(source(phase_cells[0]))
        )

    def test_factorial_builds_and_validates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            matrix = build_arms(root / "arms")
            report = validate(
                root / "arms",
                output=root / "readiness.json",
            )
            with self.assertRaises(RuntimeError):
                build_arms(root / "arms")

        self.assertTrue(report["ok"], report["failed"])
        self.assertTrue(report["ready_for_local_ab"])
        self.assertEqual(
            {
                (row["retry"], row["phase_guard"])
                for row in matrix["arms"].values()
            },
            {("0", "0"), ("0", "1"), ("1", "0"), ("1", "1")},
        )
        self.assertEqual(
            matrix["experiment"]["fixed"]["ARC3_HP_EARLY_FORK"],
            "0",
        )
        self.assertEqual(
            matrix["experiment"]["fixed"]["ARC3_PHASE_FAILURE_HINTS"],
            "0",
        )

    def test_generated_arm_wrapper_behavior_matches_factorial(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            arms_dir = Path(directory) / "arms"
            matrix = build_arms(arms_dir)
            grid = [[0] * 8 for _ in range(8)]

            for arm, record in matrix["arms"].items():
                with self.subTest(arm=arm):
                    config = self._runtime_config(arms_dir, arm)
                    original_calls: list[tuple[str, str]] = []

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
                            original_calls.append(
                                (str(action_name), str(action_data))
                            )
                            return ("original_guard", "passed")

                    with patch(
                        "src.arc3_runtime_postprocess."
                        "install_sandbox_process_cleanup",
                        return_value={"installed": True},
                    ):
                        status = install(
                            FakeAgent,
                            config=config,
                            strict=True,
                        )
                    self.assertTrue(status["installed"], status)
                    agent = FakeAgent()
                    agent._last_step_summary = {}
                    agent._current_valid_actions = ["ACTION1", "ACTION2"]
                    controller = RuntimeController(config)
                    controller.phase_failures[
                        phase_failure_key(grid, 1, "UP", ())
                    ] = 1
                    agent._runtime_postprocess = controller

                    first = agent._action_guard_hook(
                        grid,
                        "ACTION1",
                        {},
                        level=1,
                        remaining=[],
                    )
                    if record["phase_guard"] == "1":
                        self.assertEqual(first[0], "known_phase_failure")
                        self.assertEqual(original_calls, [])
                        second = agent._action_guard_hook(
                            grid,
                            "ACTION1",
                            {},
                            level=1,
                            remaining=[],
                        )
                        self.assertEqual(
                            second,
                            ("original_guard", "passed"),
                        )
                        self.assertEqual(len(original_calls), 1)
                        self.assertEqual(
                            controller.metrics.phase_failure_blocks,
                            1,
                        )
                        self.assertEqual(
                            controller.metrics.phase_failure_overrides,
                            1,
                        )
                    else:
                        self.assertEqual(
                            first,
                            ("original_guard", "passed"),
                        )
                        self.assertEqual(len(original_calls), 1)
                        self.assertEqual(
                            controller.metrics.phase_failure_blocks,
                            0,
                        )
                        self.assertEqual(
                            controller.metrics.phase_failure_overrides,
                            0,
                        )

                    self.assertFalse(config.phase_failure_hints)
                    self.assertFalse(config.immediate_repeat_latch)
                    self.assertFalse(config.first_action_guard)
                    self.assertEqual(
                        controller.metrics.phase_failure_witness_hints,
                        0,
                    )
                    self.assertEqual(
                        controller.metrics.phase_failure_fallback_hints,
                        0,
                    )


if __name__ == "__main__":
    unittest.main()
