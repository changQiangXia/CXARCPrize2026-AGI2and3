"""Replay the early-level image floor against fixed request traces."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.arc3_adaptive_context_budget import AdaptiveContextController
from src.arc3_adaptive_early_image_floor import install
from src.audit_arc3_adaptive_context_replay import audit


def _game_summary(report: dict[str, Any]) -> list[dict[str, Any]]:
    games = []
    for game in report["games"]:
        clipped = [
            {
                "step": record["step"],
                "level": record["level"],
                "before": record["image_after"],
                "reason": record["reason"],
            }
            for record in game["records"]
            if record.get("level") is not None
            and int(record["level"]) <= 3
            and int(record["image_after"]) < 6
        ]
        games.append(
            {
                "file": game["file"],
                "image_scale_counts": game["adaptive"][
                    "image_scale_counts"
                ],
                "image_share": game["image_tokens"]["share"],
                "early_below_six_records": clipped,
                "final_image_scale": game["adaptive"]["image_scale_last"],
            }
        )
    return games


def compare(request_dir: Path) -> dict[str, Any]:
    baseline = audit(request_dir)
    had_marker = hasattr(
        AdaptiveContextController,
        "_arc3_adaptive_early_image_floor",
    )
    original = AdaptiveContextController._set_image_scale
    try:
        installation = install(AdaptiveContextController)
        treatment = audit(request_dir)
    finally:
        AdaptiveContextController._set_image_scale = original
        if not had_marker:
            delattr(
                AdaptiveContextController,
                "_arc3_adaptive_early_image_floor",
            )
    baseline_games = _game_summary(baseline)
    treatment_games = _game_summary(treatment)
    return {
        "schema_version": 1,
        "request_dir": str(request_dir.resolve()),
        "installation": installation,
        "baseline": {
            "games": baseline_games,
            "summary": {
                "games": len(baseline_games),
                "records_clipped_to_six": sum(
                    len(game["early_below_six_records"])
                    for game in baseline_games
                ),
                "games_with_clipping": sum(
                    bool(game["early_below_six_records"])
                    for game in baseline_games
                ),
            },
        },
        "early6": {
            "games": treatment_games,
            "summary": {
                "games": len(treatment_games),
                "records_clipped_to_six": sum(
                    len(game["early_below_six_records"])
                    for game in treatment_games
                ),
                "games_with_clipping": sum(
                    bool(game["early_below_six_records"])
                    for game in treatment_games
                ),
            },
        },
        "claim_boundary": (
            "Fixed-trace controller replay only. It measures early image-scale "
            "exposure, not action or hidden-score gain."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("requests", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = compare(args.requests)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["baseline"]["summary"], sort_keys=True))
    print(json.dumps(report["early6"]["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
