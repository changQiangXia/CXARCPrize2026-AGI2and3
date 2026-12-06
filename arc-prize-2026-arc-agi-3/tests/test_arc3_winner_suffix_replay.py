"""Tests for fail-open winner-suffix replay integration."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from src.arc3_winner_suffix_replay import install


class FakeGameAPI:
    def __init__(self, arcade, environment):
        self._arcade = arcade
        self._scorecard_id = "card"
        self.env_name = "g01"
        self.game_id = "g01"
        self.env = environment
        self.finished = 0

    def _execute_action(self, action):
        self.env.actions.append((action.id.name, dict(action.data)))
        if action.id.name == "RESET":
            self.env.levels = 0
            self.env.state = "NOT_FINISHED"
        elif len(self.env.actions) == 4:
            self.env.levels = 1
        return self.env.frame()

    def _finish_game(self):
        self.finished += 1


class FakeEnvironment:
    def __init__(self):
        self.actions = []
        self.levels = 0
        self.state = "NOT_FINISHED"

    def frame(self):
        return SimpleNamespace(
            levels_completed=self.levels,
            state=SimpleNamespace(name=self.state),
        )

    def reset(self):
        self.actions.append(("RESET", {}))
        return self.frame()

    def step(self, action, data=None):
        self.actions.append((action.name, dict(data or {})))
        self.levels = 1
        return self.frame()


class FakeArcade:
    def __init__(self):
        self.created = []

    def make(self, env_name, **kwargs):
        environment = FakeEnvironment()
        self.created.append((env_name, kwargs, environment))
        return environment


class WinnerSuffixReplayTests(unittest.TestCase):
    def setUp(self) -> None:
        for name in (
            "_arc3_winner_suffix_replay",
            "_arc3_winner_suffix_replay_done",
        ):
            if hasattr(FakeGameAPI, name):
                delattr(FakeGameAPI, name)

    def test_replays_only_actions_after_last_reset(self) -> None:
        module = SimpleNamespace(GameAPI=FakeGameAPI)
        with tempfile.TemporaryDirectory() as temporary:
            status_path = Path(temporary) / "replay.jsonl"
            result = install(
                module,
                status_path=status_path,
                action_factory=lambda name: SimpleNamespace(name=name),
            )
            self.assertTrue(result["installed"])
            arcade = FakeArcade()
            environment = FakeEnvironment()
            agent = FakeGameAPI(arcade, environment)
            actions = [
                SimpleNamespace(
                    id=SimpleNamespace(name=name),
                    data=data,
                )
                for name, data in (
                    ("ACTION1", {}),
                    ("ACTION2", {}),
                    ("RESET", {}),
                    ("ACTION3", {}),
                )
            ]
            for action in actions[:2]:
                agent._execute_action(action)
            agent._execute_action(actions[2])
            agent._execute_action(actions[3])
            agent._finish_game()
            self.assertEqual(agent.finished, 1)
            self.assertEqual(len(arcade.created), 1)
            replay_env = arcade.created[0][2]
            self.assertEqual(
                replay_env.actions,
                [("RESET", {}), ("ACTION3", {})],
            )
            record = status_path.read_text(encoding="utf-8")
            self.assertIn('"replay_ok": true', record)
            self.assertIn('"trimmed_actions": 1', record)

    def test_no_reset_skips_replay(self) -> None:
        module = SimpleNamespace(GameAPI=FakeGameAPI)
        with tempfile.TemporaryDirectory() as temporary:
            install(
                module,
                status_path=Path(temporary) / "replay.jsonl",
            )
            arcade = FakeArcade()
            environment = FakeEnvironment()
            agent = FakeGameAPI(arcade, environment)
            for name in ("ACTION1", "ACTION2", "ACTION3", "ACTION4"):
                agent._execute_action(
                    SimpleNamespace(
                        id=SimpleNamespace(name=name),
                        data={},
                    )
                )
            agent._finish_game()
            self.assertEqual(agent.finished, 1)
            self.assertEqual(arcade.created, [])


if __name__ == "__main__":
    unittest.main()
