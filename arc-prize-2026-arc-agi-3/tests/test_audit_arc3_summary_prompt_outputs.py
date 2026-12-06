"""Tests for paired ARC3 summary-prompt output audits."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.audit_arc3_summary_prompt_outputs import audit


def _write(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")


class SummaryPromptOutputAuditTests(unittest.TestCase):
    def test_audit_reports_paired_delta_and_status_contradiction(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cases_path = root / "cases.json"
            baseline_path = root / "baseline.json"
            treatment_path = root / "treatment.json"
            _write(
                cases_path,
                {
                    "cases": [
                        {
                            "id": "game_s010",
                            "game": "game",
                            "facts": [
                                "step 10",
                                "level 2",
                                "DOWN",
                                "still on the same level",
                            ],
                        }
                    ]
                },
            )
            _write(
                baseline_path,
                {
                    "base": {
                        "rows": [
                            {
                                "case_id": "game_s010",
                                "game": "game",
                                "fact_recall": 0.5,
                                "field_coverage_rate": 0.4,
                                "label_coverage_rate": 0.0,
                                "summary_chars": 500,
                                "completion_tokens": 100,
                                "summary": "level 2 step 10 DOWN",
                            }
                        ]
                    }
                },
            )
            _write(
                treatment_path,
                {
                    "candidate": {
                        "rows": [
                            {
                                "case_id": "game_s010",
                                "game": "game",
                                "fact_recall": 0.75,
                                "field_coverage_rate": 0.8,
                                "label_coverage_rate": 1.0,
                                "summary_chars": 400,
                                "completion_tokens": 90,
                                "summary": (
                                    "CURRENT: level 2 step 10 DOWN. "
                                    "Progress: completed."
                                ),
                            }
                        ]
                    }
                },
            )
            report = audit(
                baseline_path,
                treatment_path,
                cases_path,
                baseline_prompt="base",
                treatment_prompt="candidate",
            )
        self.assertEqual(report["cases"], 1)
        self.assertAlmostEqual(
            report["delta"]["fact_recall"]["game_macro_mean"],
            0.25,
        )
        self.assertEqual(
            report["treatment_contract_audit"]["status_contradictions"],
            ["game_s010"],
        )
        self.assertEqual(
            report["treatment_contract_audit"]["contract_missing"],
            [],
        )


if __name__ == "__main__":
    unittest.main()
