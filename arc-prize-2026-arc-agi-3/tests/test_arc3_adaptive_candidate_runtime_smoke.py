"""Packaged-notebook smoke test for adaptive context and trick registry."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from src.build_arc3_adaptive_public_portfolio_candidate import (
    NOTEBOOK_NAME,
    OUTPUT_DIR,
)
from src.build_arc3_composite_candidate import (
    embedded_file_source,
    source,
)


def _load_module(path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class AdaptiveCandidateRuntimeSmokeTests(unittest.TestCase):
    def test_embedded_modules_and_profile_execute_in_notebook_order(self) -> None:
        notebook = json.loads(
            (OUTPUT_DIR / NOTEBOOK_NAME).read_text(encoding="utf-8")
        )
        adaptive_source, adaptive_count = embedded_file_source(
            notebook,
            "/kaggle/arc3_adaptive_context_budget.py",
        )
        portfolio_source, portfolio_count = embedded_file_source(
            notebook,
            "/kaggle/arc3_public_trick_portfolio.py",
        )
        self.assertEqual(adaptive_count, 1)
        self.assertEqual(portfolio_count, 1)
        profile_source = next(
            source(cell)
            for cell in notebook["cells"]
            if "ARC3_COMPOSITE_PROFILE_STATUS" in source(cell)
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            adaptive_path = root / "arc3_adaptive_context_budget.py"
            portfolio_path = root / "arc3_public_trick_portfolio.py"
            adaptive_path.write_text(adaptive_source, encoding="utf-8")
            portfolio_path.write_text(portfolio_source, encoding="utf-8")
            adaptive_module = _load_module(
                adaptive_path,
                "arc3_embedded_adaptive_context",
            )
            portfolio_module = _load_module(
                portfolio_path,
                "arc3_embedded_public_portfolio",
            )
            status_path = root / "profile_status.json"
            executable_profile = profile_source.replace(
                '"/kaggle/working/composite_profile_status.json"',
                repr(str(status_path)),
            )
            with patch.dict(
                os.environ,
                {
                    "ARC3_COMPOSITE_PROFILE": "adaptive",
                    "LOCAL_ANALYZER_CONTEXT_WINDOW": "131072",
                    "LOCAL_ANALYZER_MAX_OUTPUT": "12288",
                },
                clear=True,
            ):
                exec(executable_profile, {"__name__": "__profile_smoke__"})
                profile_status = json.loads(
                    status_path.read_text(encoding="utf-8")
                )
                settings = profile_status["settings"]
                portfolio_status = portfolio_module.build_status(
                    profile="adaptive",
                    environ=dict(os.environ),
                )

                class FakeToolAgent:
                    def __init__(self) -> None:
                        self._context_budget_tokens = 118_272
                        self._session_runtime_dir = None
                        self._session_generated_tokens = 0
                        self._last_step_summary = None
                        self._diag_name = "smoke"

                    def _ensure_session(self, state_path: Path) -> None:
                        self._session_runtime_dir = state_path.parent

                    def _estimate_request_input_tokens(
                        self,
                        messages,
                        *,
                        tools=None,
                    ):
                        return 100_000

                    def _trim_messages_for_context(
                        self,
                        messages,
                        **kwargs,
                    ):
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
                        self._last_step_summary = {
                            "level": 1,
                            "end_action_num": 1,
                            "level_transition": False,
                        }
                        return "ok"

                vision = SimpleNamespace(
                    current_grid_image_upscale=lambda: 10,
                )
                config = adaptive_module.AdaptiveContextConfig.from_env(
                    environ=dict(os.environ),
                    base_budget_tokens=118_272,
                )
                install_status = adaptive_module.install(
                    FakeToolAgent,
                    vision,
                    base_budget_tokens=118_272,
                    telemetry_dir=root / "telemetry",
                    status_path=root / "adaptive_status.json",
                    config=config,
                    split_image_tokens=lambda messages: (messages, 17_000),
                )
                agent = FakeToolAgent()
                state_path = root / "game" / "state.json"
                self.assertEqual(agent.analyze(state_path), "ok")
                agent._accumulate_usage_tokens(
                    {
                        "prompt_tokens": 100_000,
                        "cached_tokens": 80_000,
                        "completion_tokens": 500,
                    }
                )
                messages = [
                    {"role": "system", "content": "system"},
                    {"role": "user", "content": "state"},
                ]
                self.assertEqual(
                    agent._trim_messages_for_context(messages),
                    messages,
                )
                self.assertEqual(
                    agent._trim_messages_for_context(messages),
                    messages,
                )
                self.assertTrue(install_status["installed"])
                self.assertEqual(
                    agent._arc3_adaptive_budget.image_scale,
                    6,
                )
                self.assertAlmostEqual(
                    agent._arc3_adaptive_budget.cache_hit_ema,
                    0.8,
                )
                self.assertTrue(
                    (root / "adaptive_status.json").is_file()
                )
                self.assertTrue(
                    any((root / "telemetry").glob("*.jsonl"))
                )

        self.assertEqual(settings["ARC3_ADAPTIVE_CONTEXT_BUDGET"], "1")
        self.assertEqual(settings["ARC3_NOOP_REPEAT_GUARD"], "1")
        modes = {
            item["id"]: item["mode"]
            for item in portfolio_status["tricks"]
        }
        self.assertEqual(modes["top3_action_prior"], "on")
        self.assertEqual(modes["dynamic_image_scale"], "on")
        self.assertIn(modes["prediction_gate"], {"off", "shadow"})
        self.assertEqual(modes["winner_path_replay"], "ported_not_active")


if __name__ == "__main__":
    unittest.main()
