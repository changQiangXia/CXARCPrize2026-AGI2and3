"""Tests for split-aware expanded summary evaluation."""

from __future__ import annotations

import unittest

from src.audit_arc3_summary_expanded_eval import build_report


def _row(
    prompt: str,
    case_id: str,
    game: str,
    *,
    fact: float,
    field: float,
    chars: float,
    tokens: float,
) -> dict[str, object]:
    return {
        "prompt": prompt,
        "case_id": case_id,
        "game": game,
        "fact_recall": fact,
        "field_coverage_rate": field,
        "summary_chars": chars,
        "completion_tokens": tokens,
    }


class ExpandedSummaryAuditTests(unittest.TestCase):
    def test_reports_tune_and_holdout_paired_deltas(self) -> None:
        cases = {
            "cases": [
                {"id": "a1", "game": "a", "split": "tune"},
                {"id": "b1", "game": "b", "split": "holdout"},
            ]
        }
        compact_rows = [
            _row("compact", "a1", "a", fact=0.2, field=0.3, chars=800, tokens=200),
            _row("compact", "b1", "b", fact=0.3, field=0.4, chars=900, tokens=210),
        ]
        handoff_rows = [
            _row("handoff", "a1", "a", fact=0.5, field=0.8, chars=600, tokens=150),
            _row("handoff", "b1", "b", fact=0.6, field=0.9, chars=650, tokens=160),
        ]
        report = build_report(
            {
                "model_dir": "fixture",
                "max_new_tokens": 384,
                "compact": {"rows": compact_rows},
                "handoff": {"rows": handoff_rows},
            },
            cases,
        )
        self.assertTrue(report["ok"])
        self.assertEqual(report["splits"]["tune"]["cases"], 1)
        self.assertEqual(report["splits"]["holdout"]["cases"], 1)
        delta = report["splits"]["holdout"]["handoff_minus_compact"][
            "fact_recall"
        ]
        self.assertAlmostEqual(delta["game_macro_delta"], 0.3)
        self.assertEqual(delta["wins"], 1)
        self.assertEqual(delta["losses"], 0)


if __name__ == "__main__":
    unittest.main()
