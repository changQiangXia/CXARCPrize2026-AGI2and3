"""Tests for the level-1 retry proxy audits."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_level1_retry import _level_score, build_report


class LevelOneRetryAuditTests(unittest.TestCase):
    def test_level_score_is_capped(self) -> None:
        self.assertEqual(_level_score(25.0, 1.0), 115.0)
        self.assertEqual(_level_score(25.0, 25.0), 100.0)

    def test_reachable_proxy_does_not_reset_runs_that_end_early(self) -> None:
        runs = [
            {
                "game_id": "fixture-game",
                "actions_per_level": [100, 0],
                "base_actions_per_level": [25, 25],
                "levels_completed": 1,
            },
            {
                "game_id": "fixture-game",
                "actions_per_level": [120, 0],
                "base_actions_per_level": [25, 25],
                "levels_completed": 1,
            },
            {
                "game_id": "fixture-game",
                "actions_per_level": [150, 0],
                "base_actions_per_level": [25, 25],
                "levels_completed": 1,
            },
            {
                "game_id": "fixture-game",
                "actions_per_level": [80, 0],
                "base_actions_per_level": [25, 25],
                "levels_completed": 0,
            },
        ]
        runs.extend(
            {
                **run,
                "game_id": "fixture-control",
            }
            for run in list(runs)
        )
        with tempfile.TemporaryDirectory() as directory:
            benchmark = Path(directory) / "benchmark.json"
            benchmark.write_text(
                json.dumps(
                    {
                        "n_passes": 4,
                        "game_runs": runs,
                    }
                ),
                encoding="utf-8",
            )
            report = build_report(benchmark)

        row = report["thresholds"]["140"]
        self.assertEqual(row["reachable_reset_attempts"], 2)
        self.assertEqual(row["unreachable_failure_attempts"], 2)
        self.assertEqual(row["total_late_successes_at_risk"], 2)
        self.assertNotEqual(
            row["level_score_proxy_gain"],
            row["reachable_level_score_proxy_gain"],
        )
        self.assertIn(
            "reachable_nested_threshold_selection",
            report,
        )


if __name__ == "__main__":
    unittest.main()
