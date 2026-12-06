"""Audit mixed control/click exposure on verified successful routes."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_state_evidence_v2 import (
    EvidenceConfig,
    arbitrate_probe_modalities,
    summarize_action_effects,
    summarize_board_evidence,
)
import src.arc3_state_evidence_v2 as state_evidence_v2
from src.audit_arc3_click_operators import (
    _execute_click,
    _state_offset,
)
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET,
    _available_control_names,
    _checkpoint_indices,
    _replay_route,
)


ROOT = Path(__file__).resolve().parents[1]
RANKING_AUDIT = ROOT / "research" / "ARC3_OPTIMAL_ROUTE_RANKING_AUDIT.json"
DEFAULT_JSON = ROOT / "research" / "ARC3_MIXED_ROUTE_MODALITY_AUDIT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_MIXED_ROUTE_MODALITY_AUDIT.md"
BOOTSTRAP_ITERATIONS = 5000
BOOTSTRAP_SEED = 20261025


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _ranking_records(path: Path) -> dict[tuple[str, int], dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    output = {}
    for record in payload.get("records", []):
        continuation = next(
            item
            for item in record["strategies"]
            if item["strategy"] == "continuation"
        )
        output[(str(record["game"]), int(record["action_index"]))] = {
            "v1_any_state_hit": bool(continuation["any_state_hit"]),
            "v1_rank1_state_hit": bool(continuation["rank1_state_hit"]),
            "v1_probes": [
                str(item["probe_action"])
                for item in continuation["probes"]
            ],
        }
    return output


def _bootstrap_lower(
    by_game: dict[str, list[float]],
) -> float:
    games = sorted(by_game)
    if not games:
        return 0.0
    rng = random.Random(BOOTSTRAP_SEED)
    estimates = []
    for _ in range(BOOTSTRAP_ITERATIONS):
        selected = [rng.choice(games) for _ in games]
        values = [
            value
            for game in selected
            for value in by_game[game]
        ]
        estimates.append(statistics.mean(values))
    estimates.sort()
    return estimates[int(0.025 * (len(estimates) - 1))]


def _aggregate(records: list[dict[str, Any]]) -> dict[str, Any]:
    count = len(records)
    actual_mouse = sum(
        row["actual_next_action"].startswith("MOUSE")
        for row in records
    )
    v1_any = sum(row["v1_any_state_hit"] for row in records)
    v1_rank1 = sum(row["v1_rank1_state_hit"] for row in records)
    click_exposed = sum(row["click_exposed"] for row in records)
    click_hit = sum(row["click_state_hit"] for row in records)
    v2_any = sum(
        row["v1_any_state_hit"] or row["click_state_hit"]
        for row in records
    )
    return {
        "checkpoints": count,
        "actual_mouse": actual_mouse,
        "v1_click_exposed": sum(
            row["v1_click_exposed"] for row in records
        ),
        "v1_any_state_hits": v1_any,
        "v1_any_state_rate": v1_any / count if count else 0.0,
        "v1_rank1_state_hits": v1_rank1,
        "v1_rank1_state_rate": v1_rank1 / count if count else 0.0,
        "v2_click_exposed": click_exposed,
        "v2_click_exposure_rate": (
            click_exposed / count if count else 0.0
        ),
        "v2_click_state_hits": click_hit,
        "v2_click_state_rate": click_hit / count if count else 0.0,
        "v2_click_rank1_state_hits": sum(
            row["click_rank1_state_hit"] for row in records
        ),
        "v2_click_rank2_state_hits": sum(
            row["click_rank2_state_hit"] for row in records
        ),
        "v2_any_state_hits": v2_any,
        "v2_any_state_rate": v2_any / count if count else 0.0,
        "v2_any_delta_vs_v1": (v2_any - v1_any) / count if count else 0.0,
        "click_errors": sum(
            any(row["click_errors"]) for row in records
        ),
        "click_error_count": sum(
            len(row["click_errors"]) for row in records
        ),
    }


def build_report(
    dataset: Path = DEFAULT_DATASET,
    ranking_path: Path = RANKING_AUDIT,
) -> dict[str, Any]:
    ranking = _ranking_records(ranking_path)
    ranking_payload = json.loads(ranking_path.read_text(encoding="utf-8"))
    excluded = set(ranking_payload.get("missing_games") or [])
    records = []
    games = []
    for route_path in sorted((dataset / "routes").glob("*_route.json")):
        route = json.loads(route_path.read_text(encoding="utf-8"))
        game = str(route["game_name"])
        if game in excluded:
            continue
        checkpoints = _checkpoint_indices(route)
        snapshots_at = {
            int(checkpoint["action_index"])
            for checkpoint in checkpoints
        }
        replay = _replay_route(route, dataset, snapshots_at)
        frames = replay["frames"]
        actions = replay["actions"]
        valid_actions = _available_control_names(route)
        game_records = []
        for checkpoint in checkpoints:
            action_index = int(checkpoint["action_index"])
            frame_index = int(checkpoint["frame_index"])
            actual_next = actions[frame_index + 1]
            baseline = ranking[(game, action_index)]
            effect_start = max(1, frame_index - 7)
            effects = summarize_action_effects(
                frames[effect_start : frame_index + 1],
                actions[effect_start : frame_index + 1],
                valid_actions=valid_actions,
                max_observations=8,
                click_repeat_radius=16,
            )
            board = summarize_board_evidence(
                frames[frame_index],
                frames[frame_index - 1],
                frames[max(0, frame_index - 7) : frame_index + 1],
                config=EvidenceConfig(history_window=8),
                valid_actions=valid_actions,
                last_action=actions[frame_index],
                recent_actions=actions[
                    max(0, frame_index - 7) : frame_index
                ],
            )
            board["action_effects"] = effects
            arbitrated = arbitrate_probe_modalities(
                board,
                effects,
                max_controls=2,
                max_clicks=2,
            )
            probes = arbitrated["probe_candidates"]
            coordinates = (probes.get("coordinate_probes_rc") or [])[:2]
            click_records = []
            for coordinate in coordinates:
                candidate = (int(coordinate[0]), int(coordinate[1]))
                state_offset = None
                click_error = None
                grid, _level, click_error = _execute_click(
                    replay["snapshots"][action_index],
                    candidate,
                    timeout_seconds=1.0,
                )
                if grid is not None:
                    state_offset = _state_offset(
                        grid,
                        frames,
                        replay["levels"],
                        frame_index,
                    )
                reason = (
                    probes.get("coordinate_probe_reasons") or {}
                ).get(f"{candidate[0]},{candidate[1]}")
                click_records.append(
                    {
                        "candidate": list(candidate),
                        "reason": reason,
                        "state_offset": state_offset,
                        "state_hit": state_offset is not None,
                        "error": click_error,
                    }
                )
            click_state_hit = any(
                item["state_hit"] for item in click_records
            )
            click_rank1_state_hit = bool(
                click_records and click_records[0]["state_hit"]
            )
            click_rank2_state_hit = bool(
                len(click_records) >= 2 and click_records[1]["state_hit"]
            )
            row = {
                "game": game,
                "game_id": route["game_id"],
                "level": int(checkpoint["level"]),
                "offset": int(checkpoint["offset"]),
                "action_index": action_index,
                "actual_next_action": actual_next,
                "v1_probes": baseline["v1_probes"],
                "v1_click_exposed": any(
                    action.startswith("MOUSE")
                    for action in baseline["v1_probes"]
                ),
                "v1_rank1_state_hit": baseline["v1_rank1_state_hit"],
                "v1_any_state_hit": baseline["v1_any_state_hit"],
                "v2_primary_modality": probes.get(
                    "primary_modality"
                ),
                "v2_action_probes": probes.get("action_probes") or [],
                "v2_click_candidates": click_records,
                "click_exposed": bool(click_records),
                "click_state_hit": click_state_hit,
                "click_rank1_state_hit": click_rank1_state_hit,
                "click_rank2_state_hit": click_rank2_state_hit,
                "click_errors": [
                    item["error"]
                    for item in click_records
                    if item["error"]
                ],
            }
            records.append(row)
            game_records.append(row)
        games.append(
            {
                "game": game,
                "checkpoints": len(game_records),
                "v1_any_state_hits": sum(
                    row["v1_any_state_hit"] for row in game_records
                ),
                "v2_click_state_hits": sum(
                    row["click_state_hit"] for row in game_records
                ),
                "v2_any_state_hits": sum(
                    row["v1_any_state_hit"] or row["click_state_hit"]
                    for row in game_records
                ),
            }
        )

    by_game_delta: dict[str, list[float]] = defaultdict(list)
    by_offset = defaultdict(list)
    for row in records:
        delta = float(
            bool(row["click_state_hit"]) and not row["v1_any_state_hit"]
        )
        by_game_delta[row["game"]].append(delta)
        by_offset[row["offset"]].append(row)
    summary = {
        **_aggregate(records),
        "games": len(games),
        "any_state_delta_game_bootstrap_lower": _bootstrap_lower(
            by_game_delta
        ),
        "games_with_increment": sum(
            any(value > 0 for value in values)
            for values in by_game_delta.values()
        ),
        "games_without_increment": sum(
            not any(value > 0 for value in values)
            for values in by_game_delta.values()
        ),
        "zero_click_errors": not any(
            row["click_errors"] for row in records
        ),
    }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "purpose": (
            "Measure mixed control/click exposure on verified successful "
            "route checkpoints."
        ),
        "claim_boundary": (
            "This audit measures candidate coverage and counterfactual "
            "canonical-state reachability. It is not a hidden-score estimate."
        ),
        "dataset": str(dataset),
        "ranking_audit": {
            "path": str(ranking_path),
            "sha256": _sha256(ranking_path),
        },
        "state_evidence_v2_sha256": _sha256(
            Path(state_evidence_v2.__file__)
        ),
        "tested_mixed_max_clicks": 2,
        "production_mixed_max_clicks": 1,
        "click_probe_timeout_seconds": 1.0,
        "summary": summary,
        "games": sorted(games, key=lambda item: item["game"]),
        "offsets": {
            str(offset): _aggregate(rows)
            for offset, rows in sorted(by_offset.items())
        },
        "records": records,
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC-AGI-3 Mixed Route Modality Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        "Verified successful-route checkpoints only. This measures local "
        "candidate coverage and canonical-state reachability, not hidden score.",
        "",
        "## Overall",
        "",
        "| Metric | V1 | V2 | Delta |",
        "|---|---:|---:|---:|",
        f"| Click probes exposed | {summary['v1_click_exposed']} | "
        f"{summary['v2_click_exposed']} | "
        f"{summary['v2_click_exposed'] - summary['v1_click_exposed']:+d} |",
        f"| Any-probe canonical hits | {summary['v1_any_state_hits']} | "
        f"{summary['v2_any_state_hits']} | "
        f"{summary['v2_any_state_hits'] - summary['v1_any_state_hits']:+d} |",
        "",
        f"- Checkpoints: `{summary['checkpoints']}`",
        f"- Games: `{summary['games']}`",
        f"- V2 any-state rate: `{summary['v2_any_state_rate']:.3f}`",
        f"- V2 delta vs V1: "
        f"`{summary['v2_any_delta_vs_v1']:+.3f}`",
        f"- Game-bootstrap 95% lower bound: "
        f"`{summary['any_state_delta_game_bootstrap_lower']:+.3f}`",
        f"- Games with an incremental hit: "
        f"`{summary['games_with_increment']}`",
        f"- Counterfactual click errors: `{summary['click_errors']}`",
        "",
        "## By offset",
        "",
        "| Offset | Checkpoints | V1 any | V2 any | V2 click exposed | "
        "V2 click hits |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for offset, row in sorted(
        report["offsets"].items(),
        key=lambda item: int(item[0]),
    ):
        lines.append(
            f"| {offset} | {row['checkpoints']} | "
            f"{row['v1_any_state_rate']:.3f} | "
            f"{row['v2_any_state_rate']:.3f} | "
            f"{row['v2_click_exposed']} | {row['v2_click_state_hits']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--ranking", type=Path, default=RANKING_AUDIT)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = build_report(args.dataset, args.ranking)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.parent.mkdir(parents=True, exist_ok=True)
    args.output_markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
