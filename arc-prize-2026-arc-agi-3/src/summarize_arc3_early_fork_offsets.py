"""Summarize corrected early-fork offset scans."""

from __future__ import annotations

import json
import random
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SCAN = ROOT / "research" / "ARC3_EARLY_FORK_OFFSET_SCAN.json"
BENCHMARK = ROOT / "external" / "tufa_duck_example_run" / "benchmark.json"
OUTPUT = ROOT / "research" / "ARC3_EARLY_FORK_OFFSET_SUMMARY.json"
MARKDOWN = ROOT / "research" / "ARC3_EARLY_FORK_OFFSET_SUMMARY.md"


def _bootstrap_lower(values_by_game: dict[str, list[float]]) -> float:
    games = sorted(values_by_game)
    rng = random.Random(20261025)
    estimates = []
    for _ in range(5000):
        sample = [rng.choice(games) for _ in games]
        estimates.append(
            statistics.mean(
                value
                for game in sample
                for value in values_by_game[game]
            )
        )
    estimates.sort()
    return estimates[int(0.025 * (len(estimates) - 1))]


def build_summary() -> dict[str, Any]:
    scan = json.loads(SCAN.read_text(encoding="utf-8"))
    by_offset = defaultdict(list)
    for record in scan["records"]:
        by_offset[int(record["offset"])].append(record)
    benchmark = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    runs = benchmark["game_runs"]
    offsets = {}
    for offset, records in sorted(by_offset.items()):
        counts = defaultdict(int)
        rank_delta = defaultdict(list)
        any_delta = defaultdict(list)
        for record in records:
            current = next(
                item
                for item in record["strategies"]
                if item["strategy"] == "current"
            )
            treatment = next(
                item
                for item in record["strategies"]
                if item["strategy"] == "continuation"
            )
            counts["current_rank1"] += int(current["rank1_state_hit"])
            counts["fork_rank1"] += int(treatment["rank1_state_hit"])
            counts["current_any"] += int(current["any_state_hit"])
            counts["fork_any"] += int(treatment["any_state_hit"])
            rank_delta[record["game"]].append(
                float(treatment["rank1_state_hit"])
                - float(current["rank1_state_hit"])
            )
            any_delta[record["game"]].append(
                float(treatment["any_state_hit"])
                - float(current["any_state_hit"])
            )
        triggered = [
            run
            for run in runs
            if run.get("actions_per_level")
            and int(run["actions_per_level"][0]) >= offset
        ]
        offsets[str(offset)] = {
            "checkpoints": len(records),
            "current_rank1_rate": counts["current_rank1"] / len(records),
            "fork_rank1_rate": counts["fork_rank1"] / len(records),
            "rank1_delta": (
                counts["fork_rank1"] - counts["current_rank1"]
            )
            / len(records),
            "rank1_game_bootstrap_lower": _bootstrap_lower(rank_delta),
            "current_any_rate": counts["current_any"] / len(records),
            "fork_any_rate": counts["fork_any"] / len(records),
            "any_delta": (
                counts["fork_any"] - counts["current_any"]
            )
            / len(records),
            "any_game_bootstrap_lower": _bootstrap_lower(any_delta),
            "tufa_triggers": len(triggered),
            "tufa_trigger_rate": len(triggered) / len(runs),
        }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": str(SCAN),
        "selected_offset": 8,
        "selection_reason": (
            "Highest rank-1 delta among scanned early offsets with a positive "
            "game-cluster bootstrap lower bound and near-full Tufa coverage."
        ),
        "offsets": offsets,
    }


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# ARC-AGI-3 Early-Fork Offset Summary",
        "",
        f"Created: `{summary['created_at']}`",
        "",
        "Corrected comparison: strategy probes are computed before modality "
        "arbitration mutates the action-effect object.",
        "",
        "| Offset | Checkpoints | Current rank-1 | Fork rank-1 | Delta | "
        "Bootstrap lower | Any delta | Tufa trigger rate |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for offset, row in summary["offsets"].items():
        lines.append(
            f"| {offset} | {row['checkpoints']} | "
            f"{row['current_rank1_rate']:.3f} | "
            f"{row['fork_rank1_rate']:.3f} | "
            f"{row['rank1_delta']:+.3f} | "
            f"{row['rank1_game_bootstrap_lower']:+.3f} | "
            f"{row['any_delta']:+.3f} | "
            f"{row['tufa_trigger_rate']:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Decision",
            "",
            "Select offset 8. It has the strongest rank-1 canonical-state gain "
            "among tested early offsets and retains a positive paired bootstrap "
            "lower bound. Offset 10 is an available sensitivity check, while "
            "offset 2 is rejected because its lower bound is negative.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    summary = build_summary()
    OUTPUT.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    MARKDOWN.write_text(
        render_markdown(summary),
        encoding="utf-8",
    )
    print(json.dumps(summary["offsets"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
