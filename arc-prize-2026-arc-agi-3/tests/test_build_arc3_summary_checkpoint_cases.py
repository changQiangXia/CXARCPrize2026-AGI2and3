"""Tests for game-clustered ARC3 summary checkpoint extraction."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.build_arc3_summary_checkpoint_cases import (
    build_report,
    build_transcript_report,
    context_from_messages,
    extract_facts,
)


class SummaryCheckpointCaseTests(unittest.TestCase):
    def test_context_filters_images_and_trims_user_boilerplate(self) -> None:
        messages = [
            {"role": "system", "content": "ignored"},
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "The code executed 1 action. Executed actions: DOWN. "
                            "Current state: step 10, level 2. "
                            "Only tool: python."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/png;base64,AAAA"},
                    },
                ],
            },
            {
                "role": "assistant",
                "reasoning_content": "Plan: inspect (3,4) before acting.",
            },
            {
                "role": "tool",
                "content": '{"stdout":"board_changed false"}',
            },
        ]
        context = context_from_messages(messages)
        self.assertNotIn("ignored", context)
        self.assertNotIn("base64", context)
        self.assertNotIn("Only tool:", context)
        self.assertIn("Current state: step 10, level 2.", context)
        self.assertIn("(3,4)", context)
        facts = extract_facts(context, messages)
        self.assertIn("step 10", facts)
        self.assertIn("level 2", facts)
        self.assertIn("DOWN", facts)

    def test_real_dev_requests_expand_to_forty_clustered_cases(self) -> None:
        report = build_report()
        self.assertEqual(report["game_count"], 10)
        self.assertEqual(len(report["cases"]), 40)
        self.assertTrue(
            all(len(case["facts"]) >= 4 for case in report["cases"])
        )

    def test_public_transcripts_expand_to_one_holdout_per_game(self) -> None:
        report = build_transcript_report()
        self.assertEqual(report["game_count"], 25)
        self.assertEqual(len(report["cases"]), 25)
        self.assertEqual(
            len({case["game"] for case in report["cases"]}),
            25,
        )
        self.assertEqual(report["split_case_counts"], {"tune": 17, "holdout": 8})

    def test_public_transcripts_expand_to_four_game_clustered_positions(self) -> None:
        report = build_transcript_report(
            checkpoint_fractions=(0.1, 0.35, 0.6, 0.85),
            holdout_games=8,
        )
        self.assertEqual(report["game_count"], 25)
        self.assertEqual(len(report["cases"]), 100)
        self.assertEqual(
            len({case["game"] for case in report["cases"]}),
            25,
        )
        self.assertEqual(report["split_case_counts"], {"tune": 68, "holdout": 32})
        self.assertEqual(
            {case["split"] for case in report["cases"]},
            {"tune", "holdout"},
        )
        by_game = {}
        for case in report["cases"]:
            by_game.setdefault(case["game"], set()).add(case["split"])
        self.assertTrue(all(len(splits) == 1 for splits in by_game.values()))

    def test_empty_request_directory_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            report = build_report(Path(temporary))
        self.assertEqual(report["cases"], [])
        self.assertEqual(report["game_count"], 0)


if __name__ == "__main__":
    unittest.main()
