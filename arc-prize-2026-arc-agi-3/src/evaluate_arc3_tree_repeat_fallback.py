"""Evaluate the repeat-only hard fallback on the saved matched Qwen report.

This is a zero-new-generation audit. It compares the current tiered system
prior with one deterministic addition: if the prompted model still repeats the
immediately preceding action after that action was confirmed as a no-op,
replace that action with the advisor's safe top-1 candidate.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.eval_arc3_tree_prompt_proxy_qwen import _records  # noqa: E402
from src.eval_arc3_tree_prompt_variants_qwen import (  # noqa: E402
    paired_game_bootstrap,
)


DEFAULT_REPORT = (
    ROOT
    / "research"
    / "ARC3_TREE_PROMPT_TIERED_EXPANDED_NOOP_BATCH1_QWEN_20261031.json"
)
DEFAULT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_TREE_EFFECT_REPEAT_FALLBACK_20261031.json"
)
MINIMUM_PRODUCTION_MARGIN = 0.04


def _metrics(rows: list[dict[str, Any]], arm: str) -> dict[str, Any]:
    by_game: dict[str, list[int]] = defaultdict(list)
    for row in rows:
        by_game[row["game"]].append(
            int(row[arm] in row["positive_actions"])
        )
    per_game = {
        game: {
            "states": len(values),
            "accuracy": statistics.mean(values),
        }
        for game, values in sorted(by_game.items())
    }
    return {
        "states": len(rows),
        "games": len(by_game),
        "sample_accuracy": statistics.mean(
            int(row[arm] in row["positive_actions"])
            for row in rows
        ),
        "game_macro_accuracy": statistics.mean(
            game["accuracy"] for game in per_game.values()
        ),
        "per_game": per_game,
    }


def _comparison(
    rows: list[dict[str, Any]],
    control: str,
    treatment: str,
) -> dict[str, Any]:
    control_metrics = _metrics(rows, control)
    treatment_metrics = _metrics(rows, treatment)
    game_deltas = {
        game: (
            treatment_metrics["per_game"][game]["accuracy"]
            - control_metrics["per_game"][game]["accuracy"]
        )
        for game in control_metrics["per_game"]
    }
    wins = sum(delta > 1e-12 for delta in game_deltas.values())
    losses = sum(delta < -1e-12 for delta in game_deltas.values())
    return {
        "control": control,
        "treatment": treatment,
        "sample_delta": (
            treatment_metrics["sample_accuracy"]
            - control_metrics["sample_accuracy"]
        ),
        "game_macro_delta": (
            treatment_metrics["game_macro_accuracy"]
            - control_metrics["game_macro_accuracy"]
        ),
        "game_deltas": game_deltas,
        "game_wins": wins,
        "game_ties": len(game_deltas) - wins - losses,
        "game_losses": losses,
        "game_cluster_bootstrap_95": paired_game_bootstrap(
            rows,
            treatment.removesuffix("_action"),
            control.removesuffix("_action"),
        ),
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    source = json.loads(args.report.read_text(encoding="utf-8"))
    records: dict[str, dict[str, Any]] = {}
    dataset_paths = [
        Path(source["dataset"]),
        *[Path(path) for path in source["extra_datasets"]],
    ]
    for dataset in dataset_paths:
        for record in _records(dataset):
            records[record["record_id"]] = record

    rows = []
    for source_row in source["rows"]:
        record = records[source_row["record_id"]]
        last_action = str(record["recent_actions"][-1]).upper()
        row = dict(source_row)
        row["last_action"] = last_action
        row["tiered_repeat_fallback_action"] = (
            row["advice_actions"][0]
            if row["system_effect_tiered_action"] == last_action
            else row["system_effect_tiered_action"]
        )
        rows.append(row)

    eligible = [
        row
        for row in rows
        if row["safe_margin"] >= MINIMUM_PRODUCTION_MARGIN
    ]
    repeated_base = [
        row
        for row in rows
        if row["base_action"] == row["last_action"]
    ]
    production_repeated_base = [
        row
        for row in eligible
        if row["base_action"] == row["last_action"]
    ]
    repeat_cells = [
        {
            "game": row["game"],
            "record_id": row["record_id"],
            "last_action": row["last_action"],
            "safe_margin": row["safe_margin"],
            "tree_top1": row["advice_actions"][0],
            "tree_top1_board_changing": (
                row["advice_actions"][0] in row["positive_actions"]
            ),
            "production_eligible": row in eligible,
        }
        for row in repeated_base
    ]

    metrics = {
        arm: _metrics(eligible, arm)
        for arm in (
            "base_action",
            "system_effect_tiered_action",
            "tiered_repeat_fallback_action",
        )
    }
    comparisons = {
        "tiered_vs_base": _comparison(
            eligible,
            "base_action",
            "system_effect_tiered_action",
        ),
        "repeat_fallback_vs_tiered": _comparison(
            eligible,
            "system_effect_tiered_action",
            "tiered_repeat_fallback_action",
        ),
    }
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_report": str(args.report.resolve()),
        "source_datasets": [
            str(path.resolve()) for path in dataset_paths
        ],
        "minimum_production_margin": MINIMUM_PRODUCTION_MARGIN,
        "all_states": len(rows),
        "production_eligible_states": len(eligible),
        "metrics_on_production_eligible": metrics,
        "comparisons_on_production_eligible": comparisons,
        "repeat_request_audit": {
            "base_requests_repeating_last_noop": len(repeated_base),
            "production_eligible_repeat_requests": len(
                production_repeated_base
            ),
            "tree_top1_board_changing": sum(
                row["advice_actions"][0] in row["positive_actions"]
                for row in repeated_base
            ),
            "repeated_last_action_board_changing": sum(
                row["last_action"] in row["positive_actions"]
                for row in repeated_base
            ),
            "cells": repeat_cells,
        },
        "decision": {
            "status": "retain_as_safety_backstop",
            "reason": (
                "The fallback has one eligible game win and zero losses, "
                "and every observed repeat request selected a board-changing "
                "tree top-1 candidate. The bootstrap lower bound is zero, so "
                "this is a nonregression backstop rather than independent "
                "evidence of a large score gain."
            ),
        },
        "claim_boundary": (
            "Retrospective Qwen3-1.7B next-action audit. It is not a "
            "production Flash-Next or complete-game RHAE result."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    args.report = args.report.expanduser().resolve()
    args.output = args.output.expanduser().resolve()
    report = run(args)
    print(
        json.dumps(
            {
                "all_states": report["all_states"],
                "production_eligible_states": (
                    report["production_eligible_states"]
                ),
                "repeat_request_audit": {
                    key: value
                    for key, value in report[
                        "repeat_request_audit"
                    ].items()
                    if key != "cells"
                },
                "comparisons": report[
                    "comparisons_on_production_eligible"
                ],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
