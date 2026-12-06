"""Tests for game-clustered event-anchor expansion."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.build_arc3_event_anchor_bank import (
    _level_before_action,
    build_anchor_bank,
    select_anchor_indexes,
)


def run(
    game_id: str,
    *,
    started_at: str,
    actions: int,
    actions_per_level: list[int],
    completed: int,
) -> dict:
    history = [
        {
            "action": {"id": f"ACTION{index % 4 + 1}", "data": {}},
            "generated_tokens": 100 + index * 3,
            "uncached_input_tokens": 20 + index,
            "wallclock_seconds": 1.0 + index / 10,
        }
        for index in range(actions)
    ]
    return {
        "game_id": game_id,
        "started_at": started_at,
        "history": history,
        "actions_per_level": actions_per_level,
        "levels_completed": completed,
        "number_of_levels": len(actions_per_level),
        "final_score": float(completed),
        "state": "gave_up",
    }


class EventAnchorBankTests(unittest.TestCase):
    def test_level_lookup_skips_empty_levels(self) -> None:
        self.assertEqual(_level_before_action(0, [3, 0, 2]), 1)
        self.assertEqual(_level_before_action(2, [3, 0, 2]), 1)
        self.assertEqual(_level_before_action(3, [3, 0, 2]), 3)
        self.assertEqual(_level_before_action(4, [3, 0, 2]), 3)
        self.assertEqual(_level_before_action(5, [3, 0, 2]), 4)

    def test_selection_keeps_edges_and_quantiles(self) -> None:
        item = run(
            "aa00-deadbeef",
            started_at="2026-01-01T00:00:00Z",
            actions=40,
            actions_per_level=[10, 10, 20],
            completed=3,
        )
        events = {
            4: {"board_changed": False, "batch_size": 1},
            8: {"board_changed": True, "batch_size": 5},
            9: {"board_changed": True, "batch_size": 1, "level_completed": True},
        }
        indexes, reasons = select_anchor_indexes(
            item,
            events,
            max_anchors=12,
        )
        self.assertEqual(len(indexes), 12)
        self.assertEqual(len(indexes), len(set(indexes)))
        self.assertIn(0, indexes)
        self.assertIn(39, indexes)
        self.assertIn("start", reasons[0])
        self.assertIn("pre_terminal", reasons[39])
        self.assertTrue(
            {"quantile_20", "quantile_40", "quantile_60", "quantile_80"}
            <= {
                reason
                for values in reasons.values()
                for reason in values
            }
        )

    def test_bank_is_deterministic_and_game_clustered(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            benchmark = root / "benchmark.json"
            events = root / "events"
            events.mkdir()
            manifest = root / "preferences.json"
            runs = []
            for pass_index in (1, 0):
                for game, short in (
                    ("aa00-deadbeef", "aa00"),
                    ("bb11-cafebabe", "bb11"),
                ):
                    runs.append(
                        run(
                            game,
                            started_at=(
                                f"2026-01-01T00:0{pass_index}:"
                                f"00Z"
                            ),
                            actions=18 + pass_index,
                            actions_per_level=[6, 0, 12],
                            completed=2,
                        )
                    )
                    self.assertEqual(short, game.split("-", 1)[0])
            benchmark.write_text(
                json.dumps(
                    {
                        "label": "unit",
                        "n_passes": 2,
                        "solver_label": "unit-model",
                        "game_runs": runs,
                    }
                ),
                encoding="utf-8",
            )
            manifest.write_text(
                json.dumps(
                    {
                        "games": {
                            "train": ["aa00"],
                            "validation": ["bb11"],
                        }
                    }
                ),
                encoding="utf-8",
            )
            for game in ("aa00-deadbeef", "bb11-cafebabe"):
                event_rows = [
                    {
                        "type": "action",
                        "action_display": f"ACTION{index % 4 + 1}",
                        "board_changed": index != 5,
                        "batch_size": 3 if index == 8 else 1,
                        "level_completed": index == 5,
                    }
                    for index in range(20)
                ]
                (events / f"{game}_p0_events.jsonl").write_text(
                    "".join(json.dumps(row) + "\n" for row in event_rows),
                    encoding="utf-8",
                )
            output = root / "bank.json"
            first = build_anchor_bank(
                benchmark_path=benchmark,
                events_dir=events,
                preference_manifest=manifest,
                output=output,
                max_anchors=12,
            )
            second_run = root / "bank-second.json"
            second = build_anchor_bank(
                benchmark_path=benchmark,
                events_dir=events,
                preference_manifest=manifest,
                output=second_run,
                max_anchors=12,
            )
        self.assertEqual(first["counts"]["game_clusters"], 2)
        self.assertEqual(first["counts"]["runs"], 4)
        self.assertEqual(first["counts"]["raw_anchors"], 48)
        self.assertEqual(first["counts"]["train_games"], 1)
        self.assertEqual(first["counts"]["validation_games"], 1)
        self.assertEqual(first["coverage"]["split_games"], {
            "train": ["aa00"],
            "validation": ["bb11"],
        })
        self.assertEqual(
            first["counts"]["event_logged_pass_zero_runs"],
            2,
        )
        self.assertEqual(first["anchors"], second["anchors"])
        ids = [item["id"] for item in first["anchors"]]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
