"""Tests for the H58/H59 matched summary-compaction auditor."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_semantic_compaction_pair import audit_pair


def _write_run(
    root: Path,
    *,
    treatment: bool,
    mean_score: float,
    first_score: float,
    second_score: float,
) -> None:
    root.mkdir(parents=True)
    first_levels = 6.0 if treatment else 6.0
    second_levels = 3.0 if treatment else 2.0
    (root / "summary.txt").write_text(
        "mean score: "
        f"{mean_score:.2f}\n"
        "total actions: 300\n"
        "total tokens: 90000\n"
        "per-game (mean across passes):\n"
        f"  game-a-11111111: score={first_score:.2f}, "
        f"levels={first_levels:.1f}/6, actions=100, tokens=30000\n"
        f"  game-b-22222222: score={second_score:.2f}, "
        f"levels={second_levels:.1f}/8, actions=200, tokens=60000\n",
        encoding="utf-8",
    )
    transcripts = root / "transcripts"
    transcripts.mkdir()
    if treatment:
        (transcripts / "game-a.txt").write_text(
            "[ANALYZER STATUS]\n"
            "rolling_summary: 5000 chars of summary after 0 chars of reasoning, "
            "32768 new context tokens since the previous attempt\n"
            "[ROLLING SUMMARY]\n"
            "Current level 2 action 17. Verified mechanics and evidence: "
            "LEFT failed. Hypothesis remains uncertain. Plan next probes. "
            "Remaining budget and cooldown counter. Observed facts; "
            "assumptions are separated.\n",
            encoding="utf-8",
        )
        (root / "game-a_p0_requests.jsonl").write_text(
            json.dumps(
                {
                    "event": "request",
                    "messages": [
                        {"role": "system", "content": "system"},
                        {
                            "role": "user",
                            "content": "summary request",
                            "_arc3_control": "summary",
                        },
                        {
                            "role": "assistant",
                            "content": "summary reply",
                            "_arc3_control": "summary",
                        },
                        {"role": "user", "content": "next observation"},
                    ],
                }
            )
            + "\n",
            encoding="utf-8",
        )
    else:
        (transcripts / "game-a.txt").write_text(
            "control transcript\n",
            encoding="utf-8",
        )
    (root / "kernel.log").write_text("clean run\n", encoding="utf-8")


class SemanticCompactionPairAuditTests(unittest.TestCase):
    def test_matched_gain_and_summary_passes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            control = root / "control"
            treatment = root / "treatment"
            _write_run(
                control,
                treatment=False,
                mean_score=60.0,
                first_score=100.0,
                second_score=20.0,
            )
            _write_run(
                treatment,
                treatment=True,
                mean_score=70.0,
                first_score=100.0,
                second_score=40.0,
            )
            report = audit_pair(control, treatment)
            self.assertTrue(report["ok"])
            self.assertEqual(report["failed"], [])
            self.assertEqual(report["mean_score_delta"], 10.0)
            self.assertEqual(report["completed_level_delta"], 1.0)
            self.assertEqual(
                report["summary_events"]["accepted_summaries"],
                1,
            )
            self.assertEqual(
                report["summary_events"]["summary_text_count"],
                1,
            )
            self.assertTrue(
                all(
                    count == 1
                    for count in report["summary_events"][
                        "summary_field_coverage"
                    ].values()
                )
            )
            self.assertEqual(
                report["replacement_requests"][
                    "bounded_summary_pair_requests"
                ],
                1,
            )

            replacement_report = audit_pair(
                control,
                treatment,
                require_replacement=True,
                require_structured_summary=True,
            )
            self.assertTrue(replacement_report["ok"])

    def test_missing_summary_or_lost_win_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            control = root / "control"
            treatment = root / "treatment"
            _write_run(
                control,
                treatment=False,
                mean_score=60.0,
                first_score=100.0,
                second_score=20.0,
            )
            _write_run(
                treatment,
                treatment=False,
                mean_score=50.0,
                first_score=50.0,
                second_score=50.0,
            )
            report = audit_pair(control, treatment)
            self.assertFalse(report["ok"])
            self.assertIn("summaries_accepted", report["failed"])
            self.assertIn("no_existing_full_win_lost", report["failed"])

            replacement_report = audit_pair(
                control,
                treatment,
                require_replacement=True,
            )
            self.assertIn(
                "history_replacement_observed",
                replacement_report["failed"],
            )


if __name__ == "__main__":
    unittest.main()
