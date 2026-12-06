from __future__ import annotations

import unittest
from types import SimpleNamespace

from src.build_arc3_agi_boys_v83_startup_safe_candidate import (
    _benchmark_reliability_prefix,
)


class StartupSafeRuntimeTests(unittest.TestCase):
    def test_start_reset_retry_reuses_and_resets_failed_environment(self) -> None:
        class Environment:
            def __init__(self) -> None:
                self.observation_space = None
                self.resets = 0

            def reset(self) -> None:
                self.resets += 1
                self.observation_space = object()

        class Arcade:
            calls = 0

            @classmethod
            def make(cls, _self, game_id):
                cls.calls += 1
                self = cls()
                self.game_id = game_id
                return Environment()

        namespace = {
            "__name__": "startup_safe_test",
            "arc_agi": SimpleNamespace(Arcade=Arcade),
            "time": SimpleNamespace(sleep=lambda _: None),
        }
        code = _benchmark_reliability_prefix().replace(
            "import arc_agi\n",
            "",
            1,
        )
        exec(compile(code, "<startup-safe-test>", "exec"), namespace)
        result = namespace["_gw_make_with_retry"](
            Arcade(),
            "game",
        )
        self.assertIsNotNone(result.observation_space)
        self.assertEqual(result.resets, 1)
        self.assertEqual(Arcade.calls, 1)


if __name__ == "__main__":
    unittest.main()
