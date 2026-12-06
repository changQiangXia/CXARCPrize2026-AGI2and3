"""Tests for the ARC3 level-1 scheduler priority floor."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace

from src.arc3_level1_priority import (
    Level1PriorityConfig,
    install_level1_priority_floor,
)


def _module(name: str, value: float) -> ModuleType:
    module = ModuleType(name)
    module.priority_value = lambda state: value
    return module


class Level1PriorityTests(unittest.TestCase):
    def test_floor_only_applies_to_early_level_one(self) -> None:
        module = _module("scheduler", 10.0)
        install_level1_priority_floor(
            [module],
            config=Level1PriorityConfig(floor=250, max_actions=75),
        )
        self.assertEqual(
            module.priority_value(
                SimpleNamespace(level=1, actions=10)
            ),
            250.0,
        )
        self.assertEqual(
            module.priority_value(
                SimpleNamespace(level=1, actions=75)
            ),
            10.0,
        )
        self.assertEqual(
            module.priority_value(
                SimpleNamespace(level=2, actions=10)
            ),
            10.0,
        )

    def test_patch_is_idempotent_and_reports_modules(self) -> None:
        one = _module("one", 1.0)
        two = _module("two", 2.0)
        first = install_level1_priority_floor([one, two])
        second = install_level1_priority_floor([one, two])
        self.assertTrue(first["installed"])
        self.assertEqual(
            set(first["patched_modules"]),
            {"one", "two"},
        )
        self.assertTrue(second["installed"])
        self.assertEqual(
            set(second["already_patched"]),
            {"one", "two"},
        )
        self.assertEqual(
            one.priority_value(
                SimpleNamespace(level=1, actions=0)
            ),
            250.0,
        )

    def test_disabled_is_a_noop(self) -> None:
        module = _module("scheduler", 10.0)
        original = module.priority_value
        report = install_level1_priority_floor(
            [module],
            config=Level1PriorityConfig(enabled=False),
        )
        self.assertFalse(report["installed"])
        self.assertIs(module.priority_value, original)

    def test_status_artifact_is_written(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "status.json"
            install_level1_priority_floor(
                [_module("scheduler", 1.0)],
                status_path=path,
            )
            self.assertIn('"installed": true', path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
