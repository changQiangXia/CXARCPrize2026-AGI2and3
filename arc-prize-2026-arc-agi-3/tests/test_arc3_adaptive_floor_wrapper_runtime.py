"""Execution smoke tests for wrappers embedded in adaptive-floor candidates."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import Any

from src.arc3_adaptive_context_budget import (
    AdaptiveContextConfig,
    AdaptiveContextController,
)
from src.build_arc3_composite_candidate import source


ROOT = Path(__file__).resolve().parents[1]


def _embedded(
    candidate: str,
    notebook_name: str,
    target: str,
) -> str:
    notebook = json.loads(
        (
            ROOT
            / "kaggle_kernels"
            / candidate
            / notebook_name
        ).read_text(encoding="utf-8")
    )
    marker = f"%%writefile {target}\n"
    matches = [
        source(cell)
        for cell in notebook["cells"]
        if source(cell).startswith(marker)
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected one {target}, found {len(matches)}")
    return matches[0][len(marker) :]


def _execute(source: str, name: str) -> dict[str, Any]:
    namespace: dict[str, Any] = {"__name__": name}
    exec(
        compile(source, f"<{name}>", "exec"),
        namespace,
    )
    return namespace


class AdaptiveFloorWrapperRuntimeTests(unittest.TestCase):
    def test_stable_restore_embedded_source_executes(self) -> None:
        source = _embedded(
            "arc3_adaptive_floor_stable_restore",
            "arc3_adaptive_floor_stable_restore.ipynb",
            "/kaggle/arc3_adaptive_stable_restore.py",
        )
        module = _execute(source, "__stable_restore_smoke__")
        had_marker = hasattr(
            AdaptiveContextController,
            "_arc3_stable_level_image_restore",
        )
        original = AdaptiveContextController.observe_turn
        try:
            status = module["install"](AdaptiveContextController)
            self.assertTrue(status["installed"])
            controller = AdaptiveContextController(
                AdaptiveContextConfig(
                    min_budget_tokens=64_000,
                    max_budget_tokens=100_000,
                    initial_budget_tokens=80_000,
                    step_tokens=8_000,
                    image_initial=4,
                )
            )
            observation = controller.observe_turn(
                generated_tokens=5_000,
                elapsed_seconds=20.0,
                level=2,
                level_transition=True,
                action_num=20,
            )
            self.assertEqual(controller.budget_tokens, 88_000)
            self.assertEqual(controller.image_scale, 4)
            self.assertEqual(observation["image_scale"], 4)
        finally:
            AdaptiveContextController.observe_turn = original
            if not had_marker:
                delattr(
                    AdaptiveContextController,
                    "_arc3_stable_level_image_restore",
                )

    def test_early6_embedded_source_executes(self) -> None:
        source = _embedded(
            "arc3_adaptive_floor_early6",
            "arc3_adaptive_floor_early6.ipynb",
            "/kaggle/arc3_adaptive_early_image_floor.py",
        )
        module = _execute(source, "__early6_smoke__")
        had_marker = hasattr(
            AdaptiveContextController,
            "_arc3_adaptive_early_image_floor",
        )
        original = AdaptiveContextController._set_image_scale
        try:
            status = module["install"](AdaptiveContextController)
            self.assertTrue(status["installed"])
            controller = AdaptiveContextController(
                AdaptiveContextConfig(
                    image_min=4,
                    image_max=10,
                    image_initial=8,
                )
            )
            controller.last_level = 3
            self.assertTrue(
                controller._set_image_scale(4, "runtime_smoke")
            )
            self.assertEqual(controller.image_scale, 6)
            controller.last_level = 4
            self.assertTrue(
                controller._set_image_scale(4, "runtime_smoke_late")
            )
            self.assertEqual(controller.image_scale, 4)
        finally:
            AdaptiveContextController._set_image_scale = original
            if not had_marker:
                delattr(
                    AdaptiveContextController,
                    "_arc3_adaptive_early_image_floor",
                )


if __name__ == "__main__":
    unittest.main()
