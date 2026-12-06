"""Evaluate tree advice against exact same-state tried-action evidence."""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RECORDS = (
    ROOT / "datasets" / "arc3_public_noop_direction_v1" / "records.jsonl"
)
DEFAULT_EVENTS = ROOT / "external" / "tufa_duck_example_run" / "events"
DEFAULT_OOF = (
    ROOT
    / "research"
    / "ARC3_COUNTERFACTUAL_DIRECTION_EFFECT_TREES_V4_CV.json"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_TREE_UNTRIED_GATE_AUDIT_20261030.json"
)
COLOR_CHARS = "WwgGcBMPRbSYOrNp"
PRIMITIVES = ("UP", "DOWN", "LEFT", "RIGHT", "SPACE")
ENGINE_MAP = {
    "INTERACT": "SPACE",
    "ACTION1": "UP",
    "ACTION2": "DOWN",
    "ACTION3": "LEFT",
    "ACTION4": "RIGHT",
    "ACTION5": "SPACE",
}


def _load_records(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _board_text(board: Any) -> str:
    return "\n".join(
        "".join(
            COLOR_CHARS[int(value)]
            if 0 <= int(value) < len(COLOR_CHARS)
            else "?"
            for value in row
        )
        for row in board
    )


def _action(value: Any) -> str:
    text = " ".join(str(value or "").strip().upper().split())
    return ENGINE_MAP.get(text, text)


def _state_history(
    path: Path,
) -> tuple[dict[int, dict[str, Any]], dict[tuple[int, str], set[str]]]:
    events = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    initial = events[0]
    previous = _board_text(initial["board"])
    previous_level = int(initial.get("level", 1) or 1)
    action_index = 0
    by_index = {}
    tried = defaultdict(set)
    for event in events[1:]:
        if event.get("type") != "action":
            continue
        action_index += 1
        action = _action(event.get("action_display"))
        if action in PRIMITIVES:
            tried[(previous_level, previous)].add(action)
        current = _board_text(event["board"])
        by_index[action_index] = {
            "before": previous,
            "after": current,
            "level": previous_level,
            "action": action,
            "event": event,
        }
        previous = current
        previous_level = int(event.get("level", previous_level) or previous_level)
    return by_index, tried


def _metrics(rows: list[dict[str, Any]], field: str) -> dict[str, Any]:
    by_game = defaultdict(list)
    for row in rows:
        if row.get(f"{field}_accepted"):
            by_game[row["game"]].append(row)
    all_selected = [
        row for row in rows if row.get(f"{field}_accepted")
    ]
    return {
        "eligible": len(rows),
        "accepted": len(all_selected),
        "coverage": len(all_selected) / len(rows) if rows else 0.0,
        "top1_accuracy": (
            statistics.mean(
                row[f"{field}_top1"] in row["positive_actions"]
                for row in all_selected
            )
            if all_selected
            else None
        ),
        "top2_recall": (
            statistics.mean(
                bool(
                    set(row[f"{field}_top2"])
                    & set(row["positive_actions"])
                )
                for row in all_selected
            )
            if all_selected
            else None
        ),
        "per_game": {
            game: {
                "accepted": len(game_rows),
                "top1": statistics.mean(
                    row[f"{field}_top1"] in row["positive_actions"]
                    for row in game_rows
                ),
                "top2": statistics.mean(
                    bool(
                        set(row[f"{field}_top2"])
                        & set(row["positive_actions"])
                    )
                    for row in game_rows
                ),
            }
            for game, game_rows in sorted(by_game.items())
        },
    }


def _paired_gate_outcomes(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare gate policies on the same denominator.

    A rejected/clipped recommendation counts as a miss here, unlike the
    conditional accuracy in ``_metrics`` which only scores accepted rows.
    """

    full_top1 = sum(
        row["tree_top1"] in row["positive_actions"] for row in rows
    )
    full_top2 = sum(
        bool(set(row["tree_top2"]) & set(row["positive_actions"]))
        for row in rows
    )
    filtered_top1 = sum(
        bool(row["intersection"])
        and row["intersection"][0] in row["positive_actions"]
        for row in rows
    )
    filtered_top2 = sum(
        bool(set(row["intersection"]) & set(row["positive_actions"]))
        for row in rows
    )
    abstain_top1 = sum(
        bool(row["intersection"])
        and row["tree_top2"][0] in row["positive_actions"]
        for row in rows
    )
    abstain_top2 = sum(
        bool(row["intersection"])
        and bool(set(row["tree_top2"]) & set(row["positive_actions"]))
        for row in rows
    )
    rows_total = len(rows)
    return {
        "denominator": rows_total,
        "full": {
            "top1_hits": full_top1,
            "top2_hits": full_top2,
        },
        "abstain_on_empty_intersection": {
            "accepted": sum(bool(row["intersection"]) for row in rows),
            "top1_hits": abstain_top1,
            "top2_hits": abstain_top2,
        },
        "filter_to_intersection": {
            "accepted": sum(bool(row["intersection"]) for row in rows),
            "top1_hits": filtered_top1,
            "top2_hits": filtered_top2,
        },
        "filtered_minus_full": {
            "top1_hits": filtered_top1 - full_top1,
            "top2_hits": filtered_top2 - full_top2,
        },
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    records = _load_records(args.records)
    oof = json.loads(args.oof.read_text(encoding="utf-8"))
    oof_rows = {row["record_id"]: row for row in oof["oof_rows"]}
    event_cache = {}
    rows = []
    for record in records:
        game = record["game"]
        if game not in event_cache:
            paths = sorted(args.events.glob(f"{game}-*_events.jsonl"))
            if len(paths) != 1:
                raise RuntimeError(
                    f"expected one event file for {game}, found {paths}"
                )
            event_cache[game] = _state_history(paths[0])
        by_index, tried_map = event_cache[game]
        event = by_index.get(int(record["action_index"]))
        if event is None:
            raise RuntimeError(
                f"missing event for {game} action {record['action_index']}"
            )
        current_board = record["board_ascii"]
        if event["after"].rstrip("\n") != current_board.rstrip("\n"):
            raise RuntimeError(
                f"state mismatch for {game} action {record['action_index']}"
            )
        tried = set(tried_map.get((int(record["level"]), current_board), set()))
        untried = [
            action
            for action in record["valid_actions"]
            if action not in tried
        ]
        oof_row = oof_rows[record["record_id"]]
        top2 = list(oof_row["top2"])
        intersection = [action for action in top2 if action in untried]
        rows.append(
            {
                "record_id": record["record_id"],
                "game": game,
                "positive_actions": record["positive_actions"],
                "valid_actions": record["valid_actions"],
                "tried": sorted(tried),
                "untried": untried,
                "tree_top2": top2,
                "tree_top1": oof_row["prediction"],
                "intersection": intersection,
                "full_accepted": True,
                "full_top1": oof_row["prediction"],
                "full_top2": top2,
                "intersection_accepted": bool(intersection),
                "intersection_top1": top2[0],
                "intersection_top2": top2,
                "filtered_accepted": bool(intersection),
                "filtered_top1": intersection[0] if intersection else top2[0],
                "filtered_top2": intersection[:2],
                "top1_untried_accepted": oof_row["prediction"] in untried,
                "top1_untried_top1": oof_row["prediction"],
                "top1_untried_top2": top2,
            }
        )
    paired = _paired_gate_outcomes(rows)
    retain = (
        paired["filtered_minus_full"]["top2_hits"] >= 0
        and paired["filtered_minus_full"]["top1_hits"] >= 0
    )
    report = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "records": str(args.records.resolve()),
        "events": str(args.events.resolve()),
        "oof": str(args.oof.resolve()),
        "summary": {
            "rows": len(rows),
            "with_tried_evidence": sum(bool(row["tried"]) for row in rows),
            "with_untried_actions": sum(bool(row["untried"]) for row in rows),
            "with_intersection": sum(
                bool(row["intersection"]) for row in rows
            ),
            "metrics": {
                "full": _metrics(rows, "full"),
                "intersection": _metrics(rows, "intersection"),
                "filtered": _metrics(rows, "filtered"),
                "top1_untried": _metrics(rows, "top1_untried"),
            },
            "paired_gate_outcomes": paired,
        },
        "decision": {
            "retain_gate": retain,
            "status": "keep" if retain else "reject",
            "rule": (
                "Keep only if filtering to exact same-visible-state untried "
                "actions loses neither top-one nor top-two hits on the same "
                "134-state denominator."
            ),
            "reason": (
                "The gate loses top-two hits. Equal visible boards can carry "
                "different hidden state, so historical tried-action evidence "
                "is not a safe exclusion rule."
                if not retain
                else "The gate is nondegrading on this audit panel."
            ),
        },
        "rows": rows,
        "claim_boundary": (
            "Exact public no-op state replay with tree OOF probabilities. "
            "The gate tests advice coverage, not complete-game score."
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
    parser.add_argument("--records", type=Path, default=DEFAULT_RECORDS)
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--oof", type=Path, default=DEFAULT_OOF)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = run(args)
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
