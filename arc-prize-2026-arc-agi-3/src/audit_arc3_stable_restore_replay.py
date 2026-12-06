"""Compare adaptive image restoration on fixed recorded request traces."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.arc3_adaptive_context_budget import AdaptiveContextController
from src.arc3_adaptive_stable_restore import install
from src.audit_arc3_adaptive_context_replay import audit


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_STABLE_RESTORE_SHADOW_20261029.json"


def _transition_summary(
    report: dict[str, Any],
    *,
    reversal_window: int = 5,
) -> dict[str, Any]:
    games = []
    for game in report["games"]:
        records = game["records"]
        restores = []
        reversals = 0
        for index, record in enumerate(records):
            before = int(record["image_before"])
            after = int(record["image_after"])
            if (
                after > before
                and record["reason"] == "level_progress_restore_image"
            ):
                restores.append(
                    {
                        "request_index": index,
                        "step": record["step"],
                        "level": record["level"],
                        "before": before,
                        "after": after,
                    }
                )
                later = records[index + 1 : index + 1 + reversal_window]
                if any(int(item["image_after"]) < after for item in later):
                    reversals += 1
        games.append(
            {
                "file": game["file"],
                "image_scale_counts": game["adaptive"][
                    "image_scale_counts"
                ],
                "image_share": game["image_tokens"]["share"],
                "level_progress_image_restores": restores,
                "restores_reversed_within_window": reversals,
                "final_image_scale": game["adaptive"]["image_scale_last"],
            }
        )
    return {
        "games": games,
        "summary": {
            "games": len(games),
            "level_progress_image_restores": sum(
                len(game["level_progress_image_restores"])
                for game in games
            ),
            "restores_reversed_within_window": sum(
                game["restores_reversed_within_window"]
                for game in games
            ),
        },
    }


def compare(request_dir: Path) -> dict[str, Any]:
    baseline = audit(request_dir)
    had_marker = hasattr(
        AdaptiveContextController,
        "_arc3_stable_level_image_restore",
    )
    original_observe_turn = AdaptiveContextController.observe_turn
    try:
        installation = install(AdaptiveContextController)
        stable = audit(request_dir)
    finally:
        AdaptiveContextController.observe_turn = original_observe_turn
        if not had_marker:
            delattr(
                AdaptiveContextController,
                "_arc3_stable_level_image_restore",
            )
    return {
        "schema_version": 1,
        "request_dir": str(request_dir.resolve()),
        "installation": installation,
        "baseline": _transition_summary(baseline),
        "stable_restore": _transition_summary(stable),
        "claim_boundary": (
            "Fixed-trace controller replay only. It measures intervention "
            "exposure and scale stability, not action or hidden-score gain."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("requests", type=Path)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = compare(args.requests)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["baseline"]["summary"], sort_keys=True))
    print(json.dumps(report["stable_restore"]["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
