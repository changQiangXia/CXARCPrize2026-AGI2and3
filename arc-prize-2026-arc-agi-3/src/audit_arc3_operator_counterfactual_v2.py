"""Counterfactual replay of mixed control/click operators on Skyfall."""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from src.arc3_state_evidence_v2 import (
    EvidenceConfig,
    _transition_evidence,
    arbitrate_probe_modalities,
    render_action_effect_evidence,
    summarize_action_effects,
    summarize_board_evidence,
)
from src.arc3_lab.skyfall import _game_records, _load_game_module


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPO = ROOT / "external" / "skyfall_arc_agi_3_games"
DEFAULT_JSON = ROOT / "research" / "SKYFALL_OPERATOR_COUNTERFACTUAL_V2.json"
DEFAULT_MARKDOWN = ROOT / "research" / "SKYFALL_OPERATOR_COUNTERFACTUAL_V2.md"
CHECKPOINT_ACTIONS = (8, 16, 24, 32, 48, 64)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _result_grid(result: Any) -> Any | None:
    frames = getattr(result, "frame", None)
    if not frames:
        return None
    if isinstance(frames[0], list) and frames[0] and isinstance(frames[0][0], list):
        return frames[-1]
    return frames


def _action_maps() -> tuple[dict[str, Any], dict[int, str]]:
    from arcengine import GameAction

    by_verb = {
        "UP": GameAction.ACTION1,
        "DOWN": GameAction.ACTION2,
        "LEFT": GameAction.ACTION3,
        "RIGHT": GameAction.ACTION4,
        "INTERACT": GameAction.ACTION5,
        "CLICK": GameAction.ACTION6,
        "ACTION7": GameAction.ACTION7,
        "RESET": GameAction.RESET,
    }
    by_id = {
        1: "UP",
        2: "DOWN",
        3: "LEFT",
        4: "RIGHT",
        5: "INTERACT",
        6: "MOUSE",
        7: "ACTION7",
    }
    return by_verb, by_id


def _action_name(verb: str, payload: dict[str, Any]) -> str:
    if verb == "CLICK":
        return f"MOUSE(row={int(payload['y'])},col={int(payload['x'])})"
    return verb


def _mouse_coordinate(action: str) -> tuple[int, int] | None:
    match = re.fullmatch(
        r"MOUSE\(\s*(?:ROW\s*=\s*)?(-?\d+)\s*,\s*"
        r"(?:COL\s*=\s*)?(-?\d+)\s*\)",
        " ".join(str(action).split()).upper(),
    )
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def _restore_game(item: dict[str, Any], rows: list[dict[str, str]], count: int):
    from arcengine import ActionInput

    module = _load_game_module(item["game_source"], item["slug"])
    game_class = getattr(module, item["class_name"])
    game = game_class()
    by_verb, _ = _action_maps()
    for row in rows[:count]:
        verb, payload = json.loads(row["action"])
        result = game.perform_action(
            ActionInput(id=by_verb[verb], data=payload)
        )
        if result is None:
            raise RuntimeError(
                f"{item['slug']} returned no result while restoring "
                f"prefix {count}"
            )
    return game


def _checkpoint_indices(action_count: int) -> list[int]:
    """Return bounded checkpoints with at least one next canonical action."""

    return [
        count
        for count in CHECKPOINT_ACTIONS
        if 1 <= count < action_count
    ]


def _summarize_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    effects = Counter(
        str(item["probe_effect"])
        for item in records
        if item.get("probe_effect")
    )
    tested = [item for item in records if item.get("probe_error") is None]
    effective = [
        item
        for item in tested
        if item.get("probe_effect") not in {None, "unknown", "noop"}
    ]
    meaningful = [
        item
        for item in tested
        if item.get("probe_effect")
        in {"local_change", "global_change", "shape_change"}
    ]
    inferred = [item for item in tested if item.get("inferred")]
    actual = [
        item
        for item in records
        if item.get("actual_next_effect") is not None
    ]
    rank_stats: dict[str, dict[str, dict[str, float | int]]] = {}
    for item in tested:
        kind = str(item.get("probe_kind") or "unknown")
        rank = str(item.get("probe_rank") or "unknown")
        bucket = rank_stats.setdefault(kind, {}).setdefault(
            rank,
            {"tested": 0, "effective": 0, "rate": 0.0},
        )
        bucket["tested"] = int(bucket["tested"]) + 1
        bucket["effective"] = int(bucket["effective"]) + int(
            item.get("probe_effect") not in {None, "unknown", "noop"}
        )
    for ranks in rank_stats.values():
        for bucket in ranks.values():
            bucket["rate"] = (
                bucket["effective"] / bucket["tested"]
                if bucket["tested"]
                else 0.0
            )
    return {
        "checkpoints_examined": len(
            {item["checkpoint_key"] for item in records}
        ),
        "probes_tested": len(tested),
        "probe_errors": sum(
            item.get("probe_error") is not None for item in records
        ),
        "probe_effects": dict(effects),
        "probe_effective": len(effective),
        "probe_effective_rate": (
            len(effective) / len(tested) if tested else 0.0
        ),
        "probe_meaningful_change": len(meaningful),
        "probe_meaningful_change_rate": (
            len(meaningful) / len(tested) if tested else 0.0
        ),
        "probe_matches_actual_next": sum(
            item.get("probe_matches_actual_next") is True
            for item in records
        ),
        "probe_matches_next_state": sum(
            item.get("probe_matches_next_state") is True
            for item in records
        ),
        "probe_matches_future_state": sum(
            item.get("probe_matches_future_state") is True
            for item in records
        ),
        "probe_advances_canonical": sum(
            item.get("probe_advances_canonical") is True
            for item in records
        ),
        "rank1_probes": sum(
            str(item.get("probe_rank")) == "1"
            for item in tested
        ),
        "rank1_probe_advances_canonical": sum(
            item.get("probe_advances_canonical") is True
            and str(item.get("probe_rank")) == "1"
            for item in tested
        ),
        "actual_next_nonnoop": sum(
            item.get("actual_next_effect") not in {None, "noop"}
            for item in actual
        ),
        "actual_next_meaningful": sum(
            item.get("actual_next_effect")
            in {"local_change", "global_change", "shape_change"}
            for item in actual
        ),
        "inferred_probes_tested": len(inferred),
        "inferred_probes_effective": sum(
            item.get("probe_effect") not in {None, "unknown", "noop"}
            for item in inferred
        ),
        "probe_rank_effectiveness": rank_stats,
    }


def run_counterfactual_audit(
    repo: Path = DEFAULT_REPO,
) -> dict[str, Any]:
    """Execute ranked operator probes on exact restored Skyfall states."""

    try:
        from arcengine import ActionInput
    except ImportError as exc:
        raise RuntimeError(
            "counterfactual audit requires Python >=3.12 with arcengine"
        ) from exc

    csv.field_size_limit(10**9)
    by_verb, by_id = _action_maps()
    games = []
    records = []
    for item in _game_records(repo.resolve()):
        with item["trajectory_path"].open(
            newline="",
            encoding="utf-8",
        ) as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        action_rows = [row for row in rows if row.get("action")]
        game_records = []
        for checkpoint in _checkpoint_indices(len(action_rows)):
            frames = [
                json.loads(row["observation"])
                for row in rows[: checkpoint + 1]
            ]
            actions = [""] + [
                _action_name(*json.loads(row["action"]))
                for row in action_rows[:checkpoint]
            ]
            game = _restore_game(item, action_rows, checkpoint)
            valid_actions = [
                by_id[action_id]
                for action_id in getattr(game, "_available_actions", [])
                if action_id in by_id
            ]
            operator = summarize_action_effects(
                frames,
                actions,
                valid_actions=valid_actions,
            )
            board = summarize_board_evidence(
                frames[-1],
                frames[-2],
                frames[-8:],
                config=EvidenceConfig(history_window=8),
                valid_actions=valid_actions,
                last_action=actions[-1],
                recent_actions=actions[-8:],
            )
            board = arbitrate_probe_modalities(board, operator)
            probe_reasons = {
                str(item["action"]): item.get("reason")
                for item in operator.get("probe_controls") or []
            }
            probes = [
                {
                    "action": action,
                    "reason": probe_reasons.get(action, "control"),
                    "kind": "control",
                }
                for action in board["probe_candidates"].get(
                    "action_probes",
                    [],
                )
            ]
            probes.extend(
                {
                    "action": f"MOUSE(row={row},col={col})",
                    "reason": (
                        board["probe_candidates"]
                        .get("coordinate_probe_reasons", {})
                        .get(f"{row},{col}", "coordinate center")
                    ),
                    "kind": "coordinate",
                }
                for row, col in (
                    board.get("probe_candidates", {}).get(
                        "coordinate_probes_rc",
                        [],
                    )
                )
            )
            if not probes:
                continue
            actual_verb = _action_name(
                *json.loads(action_rows[checkpoint]["action"])
            )
            next_frame = json.loads(rows[checkpoint + 1]["observation"])
            future_frames = [
                json.loads(row["observation"])
                for row in rows[checkpoint + 1 :]
            ]
            actual_transition = _transition_evidence(
                np.asarray(frames[-1], dtype=np.int16),
                np.asarray(next_frame, dtype=np.int16),
            )
            for probe_rank, probe in enumerate(probes, start=1):
                probe_action = str(probe["action"])
                inferred = "inferred" in str(probe.get("reason", ""))
                record = {
                    "checkpoint_key": f"{item['slug']}:{checkpoint}",
                    "game": item["slug"],
                    "checkpoint": checkpoint,
                    "probe_action": probe_action,
                    "probe_reason": probe.get("reason"),
                    "probe_kind": probe.get("kind"),
                    "click_repeat_run_length": (
                        (operator.get("click_continuation") or {}).get(
                            "repeat_run_length"
                        )
                    ),
                    "probe_rank": probe_rank,
                    "inferred": inferred,
                    "actual_next_action": actual_verb,
                    "actual_next_effect": actual_transition["effect"],
                    "probe_matches_actual_next": probe_action == actual_verb,
                    "probe_matches_next_state": False,
                    "probe_matches_future_state": False,
                    "probe_future_state_offset": None,
                    "probe_advances_canonical": False,
                    "probe_effect": None,
                    "probe_error": None,
                }
                try:
                    trial = copy.deepcopy(game)
                    coordinate = _mouse_coordinate(probe_action)
                    if coordinate is None:
                        action_input = ActionInput(
                            id=by_verb[probe_action],
                            data={},
                        )
                    else:
                        row, col = coordinate
                        action_input = ActionInput(
                            id=by_verb["CLICK"],
                            data={"x": col, "y": row},
                        )
                    result = trial.perform_action(action_input)
                    grid = _result_grid(result)
                    if grid is None:
                        raise RuntimeError("probe returned no frame")
                    transition = _transition_evidence(
                        np.asarray(frames[-1], dtype=np.int16),
                        np.asarray(grid, dtype=np.int16),
                    )
                    record["probe_effect"] = transition["effect"]
                    record["probe_changed_cells"] = transition[
                        "changed_cells"
                    ]
                    record["probe_dominant_delta_rc"] = transition[
                        "dominant_delta_rc"
                    ]
                    probe_grid = np.asarray(grid, dtype=np.int16)
                    record["probe_matches_next_state"] = bool(
                        np.array_equal(
                            probe_grid,
                            np.asarray(next_frame, dtype=np.int16),
                        )
                    )
                    for offset, future_frame in enumerate(
                        future_frames,
                        start=1,
                    ):
                        if np.array_equal(
                            probe_grid,
                            np.asarray(future_frame, dtype=np.int16),
                        ):
                            record["probe_matches_future_state"] = True
                            record["probe_future_state_offset"] = offset
                            break
                    record["probe_advances_canonical"] = bool(
                        record["probe_matches_next_state"]
                        or record["probe_matches_future_state"]
                    )
                    record["probe_state"] = str(getattr(result, "state", ""))
                    record["probe_level_completed"] = bool(
                        getattr(result, "levels_completed", 0)
                        > getattr(game, "_score", 0)
                    )
                except Exception as exc:
                    record["probe_error"] = repr(exc)
                game_records.append(record)
                records.append(record)
        games.append(
            {
                "game": item["slug"],
                "canonical_actions": len(action_rows),
                "records": game_records,
            }
        )
    return {
        "schema_version": 1,
        "created_at": _utc_now(),
        "panel": "skyfall_generated",
        "purpose": "OOD operator counterfactual validation",
        "training_allowed": False,
        "state_evidence_v2_sha256": _sha256(
            Path(__file__).with_name("arc3_state_evidence_v2.py")
        ),
        "mixed_controls": 2,
        "mixed_clicks": 1,
        "games": games,
        "records": records,
        "summary": _summarize_records(records),
        "claim_boundary": (
            "Real-engine OOD evidence for operator action effects; not a "
            "hidden ARC-AGI-3 score estimate."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC3 Operator Counterfactual Audit",
        "",
        f"- Created: `{report['created_at']}`",
        f"- Panel: `{report['panel']}`",
        f"- Checkpoints examined: `{summary['checkpoints_examined']}`",
        f"- Probes tested: `{summary['probes_tested']}`",
        f"- Probe errors: `{summary['probe_errors']}`",
        f"- Probe effective rate: `{summary['probe_effective_rate']:.3f}`",
        f"- Probe meaningful-change rate: `{summary['probe_meaningful_change_rate']:.3f}`",
        f"- Probe matches actual next action: `{summary['probe_matches_actual_next']}`",
        f"- Probe matches next/future canonical state: `{summary['probe_matches_next_state']}` / `{summary['probe_matches_future_state']}`",
        f"- Probe advances canonical trajectory: `{summary['probe_advances_canonical']}`",
        f"- Rank-1 probes advancing canonical trajectory: `{summary['rank1_probe_advances_canonical']}` / `{summary['rank1_probes']}`",
        f"- Actual next action non-noop/meaningful: `{summary['actual_next_nonnoop']}` / `{summary['actual_next_meaningful']}`",
        f"- Inferred probes tested/effective: `{summary['inferred_probes_tested']}` / `{summary['inferred_probes_effective']}`",
        f"- Control rank-1 effectiveness: `{summary['probe_rank_effectiveness'].get('control', {}).get('1', {}).get('rate', 0.0):.3f}`",
        "",
        "| Game | Checkpoint | Probe | Reason | Probe effect | Actual next | Actual effect |",
        "|---|---:|---|---|---|---|---|",
    ]
    for item in report["records"]:
        lines.append(
            f"| {item['game']} | {item['checkpoint']} | "
            f"{item['probe_action']} | {item.get('probe_reason')} | "
            f"{item.get('probe_effect') or item.get('probe_error')} | "
            f"{item['actual_next_action']} | {item['actual_next_effect']} |"
        )
    lines.extend(["", report["claim_boundary"], ""])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = run_counterfactual_audit(args.repo)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(text, encoding="utf-8")
    if args.output_markdown:
        args.output_markdown.parent.mkdir(parents=True, exist_ok=True)
        args.output_markdown.write_text(
            render_markdown(report),
            encoding="utf-8",
        )
    print(text, end="")


if __name__ == "__main__":
    main()
