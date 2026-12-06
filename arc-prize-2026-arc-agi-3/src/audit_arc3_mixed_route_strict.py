"""Strict matched v1/v2 arbitration audit on successful routes."""

from __future__ import annotations

import copy
import json
import random
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.arc3_state_evidence import (
    EvidenceConfig as EvidenceConfigV1,
    arbitrate_probe_modalities as arbitrate_v1,
    summarize_action_effects as summarize_effects_v1,
    summarize_board_evidence as summarize_board_v1,
)
from src.arc3_state_evidence_v2 import (
    EvidenceConfig as EvidenceConfigV2,
    arbitrate_probe_modalities as arbitrate_v2,
    summarize_action_effects as summarize_effects_v2,
    summarize_board_evidence as summarize_board_v2,
)
from src.arc3_hypothesis_probe import _action_signature
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET,
    _available_control_names,
    _checkpoint_indices,
    _future_match,
    _normalize_action,
    _perform_action_with_timeout,
    _render_action,
    _replay_route,
    _result_grid,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "research" / "ARC3_MIXED_ROUTE_STRICT_AUDIT.json"
DEFAULT_MARKDOWN = ROOT / "research" / "ARC3_MIXED_ROUTE_STRICT_AUDIT.md"
OFFSETS = (4, 8, 16, 24)
PROBE_TIMEOUT_SECONDS = 0.5
BOOTSTRAP_SEED = 20261025
BOOTSTRAP_ITERATIONS = 5000


def _probes(board: dict[str, Any]) -> list[dict[str, str]]:
    candidates = board.get("probe_candidates") or {}
    probes = [
        {"action": str(action), "kind": "control"}
        for action in candidates.get("action_probes") or []
    ]
    probes.extend(
        {
            "action": f"MOUSE(row={row},col={col})",
            "kind": "click",
        }
        for row, col in candidates.get("coordinate_probes_rc") or []
    )
    return probes


def _execute_probe(
    snapshot: Any,
    action: str,
    frames: list[Any],
    frame_index: int,
    level_stop: int,
) -> tuple[bool, int | None, str | None]:
    trial = copy.deepcopy(snapshot)
    try:
        result = _perform_action_with_timeout(
            trial,
            _render_action(action),
            PROBE_TIMEOUT_SECONDS,
        )
        grid = _result_grid(result)
        if grid is None:
            return False, None, "probe returned no frame"
        offset = _future_match(
            grid,
            frames,
            frame_index + 1,
            level_stop + 1,
        )
        return offset is not None, offset, None
    except Exception as exc:
        return False, None, repr(exc)


def _bootstrap_lower(by_game: dict[str, list[float]]) -> float:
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


def build_report(dataset: Path = DEFAULT_DATASET) -> dict[str, Any]:
    records = []
    games = []
    for route_path in sorted((dataset / "routes").glob("*_route.json")):
        route = json.loads(route_path.read_text(encoding="utf-8"))
        game = str(route["game_name"])
        checkpoints = [
            checkpoint
            for checkpoint in _checkpoint_indices(route)
            if checkpoint["offset"] in OFFSETS
        ]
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
            level_stop = int(checkpoint["level_end"])
            effect_start = max(1, frame_index - 7)
            common = {
                "valid_actions": valid_actions,
                "last_action": actions[frame_index],
                "recent_actions": actions[
                    max(0, frame_index - 7) : frame_index
                ],
            }
            effects_v1 = summarize_effects_v1(
                frames[effect_start : frame_index + 1],
                actions[effect_start : frame_index + 1],
                valid_actions=valid_actions,
                max_observations=8,
            )
            board_v1 = summarize_board_v1(
                frames[frame_index],
                frames[frame_index - 1],
                frames[max(0, frame_index - 7) : frame_index + 1],
                config=EvidenceConfigV1(history_window=8),
                **common,
            )
            board_v1["action_effects"] = effects_v1
            board_v1 = arbitrate_v1(board_v1, effects_v1)

            effects_v2 = summarize_effects_v2(
                frames[effect_start : frame_index + 1],
                actions[effect_start : frame_index + 1],
                valid_actions=valid_actions,
                max_observations=8,
            )
            board_v2 = summarize_board_v2(
                frames[frame_index],
                frames[frame_index - 1],
                frames[max(0, frame_index - 7) : frame_index + 1],
                config=EvidenceConfigV2(history_window=8),
                **common,
            )
            board_v2["action_effects"] = effects_v2
            board_v2 = arbitrate_v2(board_v2, effects_v2)

            probes_v1 = _probes(board_v1)
            probes_v2 = _probes(board_v2)
            execution_cache: dict[str, tuple[bool, int | None, str | None]] = {}
            for action in {
                _normalize_action(probe["action"])
                for probe in probes_v1 + probes_v2
            }:
                execution_cache[action] = _execute_probe(
                    replay["snapshots"][action_index],
                    action,
                    frames,
                    frame_index,
                    level_stop,
                )

            def summarize(probes: list[dict[str, str]]) -> dict[str, Any]:
                executed = []
                for rank, probe in enumerate(probes, start=1):
                    action = _normalize_action(probe["action"])
                    hit, offset, error = execution_cache[action]
                    executed.append(
                        {
                            **probe,
                            "rank": rank,
                            "state_hit": hit,
                            "state_offset": offset,
                            "error": error,
                        }
                    )
                return {
                    "probes": executed,
                    "rank1_state_hit": bool(
                        executed and executed[0]["state_hit"]
                    ),
                    "any_state_hit": any(
                        item["state_hit"] for item in executed
                    ),
                    "errors": sum(bool(item["error"]) for item in executed),
                }

            v1 = summarize(probes_v1)
            v2 = summarize(probes_v2)
            row = {
                "game": game,
                "level": int(checkpoint["level"]),
                "offset": int(checkpoint["offset"]),
                "action_index": action_index,
                "actual_next_action": actions[frame_index + 1],
                "v1": v1,
                "v2": v2,
            }
            records.append(row)
            game_records.append(row)
        games.append(
            {
                "game": game,
                "checkpoints": len(game_records),
                "v1_any": sum(row["v1"]["any_state_hit"] for row in game_records),
                "v2_any": sum(row["v2"]["any_state_hit"] for row in game_records),
                "v1_rank1": sum(
                    row["v1"]["rank1_state_hit"] for row in game_records
                ),
                "v2_rank1": sum(
                    row["v2"]["rank1_state_hit"] for row in game_records
                ),
            }
        )

    count = len(records)
    v1_any = sum(row["v1"]["any_state_hit"] for row in records)
    v2_any = sum(row["v2"]["any_state_hit"] for row in records)
    v1_rank1 = sum(row["v1"]["rank1_state_hit"] for row in records)
    v2_rank1 = sum(row["v2"]["rank1_state_hit"] for row in records)
    any_game_delta: dict[str, list[float]] = defaultdict(list)
    rank1_game_delta: dict[str, list[float]] = defaultdict(list)
    for row in records:
        any_game_delta[row["game"]].append(
            float(row["v2"]["any_state_hit"])
            - float(row["v1"]["any_state_hit"])
        )
        rank1_game_delta[row["game"]].append(
            float(row["v2"]["rank1_state_hit"])
            - float(row["v1"]["rank1_state_hit"])
        )
    by_offset = defaultdict(list)
    for row in records:
        by_offset[str(row["offset"])].append(row)
    offsets = {}
    for offset, rows in sorted(by_offset.items(), key=lambda item: int(item[0])):
        offsets[offset] = {
            "checkpoints": len(rows),
            "v1_any_hits": sum(row["v1"]["any_state_hit"] for row in rows),
            "v2_any_hits": sum(row["v2"]["any_state_hit"] for row in rows),
            "v1_rank1_hits": sum(
                row["v1"]["rank1_state_hit"] for row in rows
            ),
            "v2_rank1_hits": sum(
                row["v2"]["rank1_state_hit"] for row in rows
            ),
        }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset),
        "offsets": list(OFFSETS),
        "probe_timeout_seconds": PROBE_TIMEOUT_SECONDS,
        "claim_boundary": (
            "Matched v1/v2 arbitration audit on successful-route states; "
            "not a hidden-score estimate."
        ),
        "summary": {
            "checkpoints": count,
            "games": len(games),
            "v1_any_hits": v1_any,
            "v2_any_hits": v2_any,
            "any_delta": v2_any - v1_any,
            "any_delta_rate": (v2_any - v1_any) / count if count else 0.0,
            "any_game_bootstrap_lower": _bootstrap_lower(any_game_delta),
            "v1_rank1_hits": v1_rank1,
            "v2_rank1_hits": v2_rank1,
            "rank1_delta": v2_rank1 - v1_rank1,
            "rank1_delta_rate": (
                (v2_rank1 - v1_rank1) / count if count else 0.0
            ),
            "rank1_game_bootstrap_lower": _bootstrap_lower(rank1_game_delta),
            "errors": sum(
                row["v1"]["errors"] + row["v2"]["errors"]
                for row in records
            ),
        },
        "games": sorted(games, key=lambda item: item["game"]),
        "offset_summary": offsets,
        "records": records,
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC-AGI-3 Strict Mixed Route Audit",
        "",
        f"Created: `{report['created_at']}`",
        "",
        "Matched v1/v2 arbitration on the same route states. Canonical hits "
        "execute the proposed probe on a restored native-engine snapshot.",
        "",
        "| Metric | V1 | V2 | Delta | Bootstrap lower |",
        "|---|---:|---:|---:|---:|",
        f"| Any-probe state hits | {summary['v1_any_hits']} | "
        f"{summary['v2_any_hits']} | {summary['any_delta']:+d} | "
        f"{summary['any_game_bootstrap_lower']:+.3f} |",
        f"| Rank-1 state hits | {summary['v1_rank1_hits']} | "
        f"{summary['v2_rank1_hits']} | {summary['rank1_delta']:+d} | "
        f"{summary['rank1_game_bootstrap_lower']:+.3f} |",
        "",
        "## By offset",
        "",
        "| Offset | Checkpoints | V1 any | V2 any | V1 rank1 | V2 rank1 |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for offset, row in sorted(
        report["offset_summary"].items(),
        key=lambda item: int(item[0]),
    ):
        lines.append(
            f"| {offset} | {row['checkpoints']} | {row['v1_any_hits']} | "
            f"{row['v2_any_hits']} | {row['v1_rank1_hits']} | "
            f"{row['v2_rank1_hits']} |"
        )
    lines.extend(["", report["claim_boundary"], ""])
    return "\n".join(lines)


def main() -> int:
    dataset = DEFAULT_DATASET
    report = build_report(dataset)
    DEFAULT_JSON.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    DEFAULT_MARKDOWN.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
