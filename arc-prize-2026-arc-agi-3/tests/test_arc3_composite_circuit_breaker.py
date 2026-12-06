"""Tests for the optional-layer circuit breaker."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from src.arc3_composite_circuit_breaker import (
    DISABLE_ON_FALLBACK,
    capture_methods,
    install,
)


class DummyAgent:
    def analyze(self, value):
        return {"ok": value}

    def _build_user_prompt(self):
        return "base"

    def _note_history_evicted(self):
        return None

    def _trim_messages_for_context(self, messages, **_kwargs):
        return messages

    def _normalize_python_actions(self, value):
        return list(value)


class CompositeCircuitBreakerTests(unittest.TestCase):
    def _restore(self, base, previous_env) -> None:
        for name, method in base.items():
            setattr(DummyAgent, name, method)
        for name in (
            "_arc3_composite_circuit_breaker",
            "_arc3_composite_circuit_breaker_active",
        ):
            if hasattr(DummyAgent, name):
                delattr(DummyAgent, name)
        for name, value in previous_env.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    def test_exception_restores_captured_memory_methods(self) -> None:
        base = capture_methods(DummyAgent)
        env_names = tuple(DISABLE_ON_FALLBACK)
        previous_env = {
            name: os.environ.get(name)
            for name in env_names
        }

        def optional_failure(_self, _value):
            raise RuntimeError("optional layer failed")

        DummyAgent.analyze = optional_failure
        try:
            with tempfile.TemporaryDirectory() as directory:
                status_path = Path(directory) / "breaker.json"
                status = install(
                    DummyAgent,
                    base,
                    status_path=status_path,
                )
                self.assertTrue(status["installed"])
                self.assertEqual(
                    DummyAgent().analyze("x"),
                    {"ok": "x"},
                )
                self.assertTrue(
                    DummyAgent._arc3_composite_circuit_breaker_active
                )
                self.assertTrue(status_path.is_file())
                self.assertEqual(
                    os.environ["ARC3_HYPOTHESIS_PROBE"],
                    "0",
                )
        finally:
            self._restore(base, previous_env)

    def test_unexpected_normalize_failure_falls_back(self) -> None:
        base = capture_methods(DummyAgent)
        previous_env = {
            name: os.environ.get(name)
            for name in DISABLE_ON_FALLBACK
        }

        def optional_failure(_self, _value):
            raise RuntimeError("normalize failed")

        DummyAgent._normalize_python_actions = optional_failure
        try:
            with tempfile.TemporaryDirectory() as directory:
                status = install(
                    DummyAgent,
                    base,
                    status_path=Path(directory) / "breaker.json",
                )
                self.assertEqual(
                    DummyAgent()._normalize_python_actions(["UP"]),
                    ["UP"],
                )
                self.assertTrue(status["triggered"])
                self.assertEqual(status["fallback_count"], 1)
                self.assertIn(
                    "_normalize_python_actions",
                    status["guarded_methods"],
                )
        finally:
            self._restore(base, previous_env)

    def test_intentional_probe_constraint_is_not_swallowed(self) -> None:
        class ProbeConstraintError(Exception):
            pass

        base = capture_methods(DummyAgent)
        previous_env = {
            name: os.environ.get(name)
            for name in DISABLE_ON_FALLBACK
        }

        def intentional_failure(_self, _value):
            raise ProbeConstraintError("guard contract")

        DummyAgent._normalize_python_actions = intentional_failure
        try:
            with tempfile.TemporaryDirectory() as directory:
                status = install(
                    DummyAgent,
                    base,
                    status_path=Path(directory) / "breaker.json",
                )
                with self.assertRaises(ProbeConstraintError):
                    DummyAgent()._normalize_python_actions(["UP"])
                self.assertFalse(status["triggered"])
                self.assertEqual(status["fallback_count"], 0)
        finally:
            self._restore(base, previous_env)


if __name__ == "__main__":
    unittest.main()
