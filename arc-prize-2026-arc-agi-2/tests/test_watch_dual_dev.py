from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from scripts.watch_dual_dev import validate_arc2, validate_arc3


ROOT = Path(__file__).resolve().parents[1]


def test_validate_arc2_requires_valid_submission_and_astra_promotion(
    tmp_path,
) -> None:
    challenges = json.loads(
        (
            ROOT
            / "input"
            / "arc-agi_evaluation_challenges.json"
        ).read_text()
    )
    submission = {
        task: [
            {
                "attempt_1": [[0]],
                "attempt_2": [[0]],
            }
            for _ in value["test"]
        ]
        for task, value in challenges.items()
    }
    (tmp_path / "qwen_baseline_submission.json").write_text(
        json.dumps(submission),
        encoding="utf-8",
    )
    submission["0934a4d8"][0]["attempt_2"] = [[1]]
    (tmp_path / "submission.json").write_text(
        json.dumps(submission),
        encoding="utf-8",
    )
    (tmp_path / "astra_expert_diagnostics.json").write_text(
        json.dumps(
            {
                "0934a4d8:0": {
                    "status": "promoted_to_attempt_2"
                }
            }
        ),
        encoding="utf-8",
    )
    ok, detail = validate_arc2(tmp_path)
    assert ok, detail


def test_validate_arc3_requires_expected_parquet_columns(tmp_path) -> None:
    path = tmp_path / "submission.parquet"
    pd.DataFrame(
        [{"row_id": "1_0", "game_id": "1", "end_of_game": True, "score": 1}]
    ).to_parquet(path, index=False)
    ok, detail = validate_arc3(tmp_path)
    assert ok, detail

    pd.DataFrame([{"row_id": "1_0"}]).to_parquet(path, index=False)
    ok, detail = validate_arc3(tmp_path)
    assert not ok
    assert "schema" in detail
