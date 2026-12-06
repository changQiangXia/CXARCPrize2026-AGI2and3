"""Build observable board-to-effective-action examples from public probes.

Each source state has four directional counterfactual labels, plus INTERACT
where available. States where more than three actions changed the board are
excluded because they mostly reflect animation rather than a useful route
choice. The output is an action-ranking dataset for game-disjoint screening,
not a hidden-score estimate.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "datasets" / "arc3_public_counterfactual_v1"
DEFAULT_OUTPUT = ROOT / "datasets" / "arc3_counterfactual_direction_v1"
ACTION_MAP = {
    "UP": "UP",
    "DOWN": "DOWN",
    "LEFT": "LEFT",
    "RIGHT": "RIGHT",
    "INTERACT": "SPACE",
}
POSITIVE_EFFECTS = {"gameplay_change", "level_completed"}
COLOR_CHARS = "WwgGcBMPRbSYOrNp"


def _stable_id(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _runtime_board(text: str) -> str:
    return "\n".join(
        "".join(
            COLOR_CHARS[int(char, 16)]
            if 0 <= int(char, 16) < len(COLOR_CHARS)
            else char
            for char in row
        )
        for row in text.splitlines()
    )


def _normalize_recent(values: Any) -> list[str]:
    if not isinstance(values, list):
        return []
    result = []
    for value in values:
        raw = str(value or "").strip().upper()
        if raw in ACTION_MAP:
            result.append(ACTION_MAP[raw])
        elif raw:
            result.append(raw)
    return result


def _board_rle(text: str) -> str:
    output = []
    for row_index, row in enumerate(text.splitlines()):
        groups = []
        start = 0
        while start < len(row):
            end = start + 1
            while end < len(row) and row[end] == row[start]:
                end += 1
            groups.append(f"{row[start]}x{end - start}")
            start = end
        output.append(f"{row_index}:{','.join(groups)}")
    return "\n".join(output)


def _prompt(record: dict[str, Any]) -> str:
    recent = record["recent_actions"]
    last_action = recent[-1] if recent else "NONE"
    return (
        "You are the strategic action advisor for an ARC-AGI-3 game. "
        "Choose the one legal action most likely to cause an immediate board "
        "or level change. Do not explain and do not choose a known no-op.\n\n"
        f"Level: {record['level']}\n"
        f"Last action: {last_action}\n"
        f"Recent actions: {', '.join(recent[-12:]) or 'none'}\n"
        f"Allowed actions: {', '.join(record['valid_actions'])}\n\n"
        "Current 64x64 color grid as run-length rows "
        "(row:colorxcount,...):\n"
        f"{record['board_rle']}\n\n"
        'Return only JSON: {"action":"'
        + "|".join(record["valid_actions"])
        + '"}'
    )


def load_records(source: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    grouped: dict[
        tuple[str, int, int, str],
        list[dict[str, Any]],
    ] = collections.defaultdict(list)
    source_rows = 0
    for path in sorted((source / "games").glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            source_rows += 1
            grouped[
                (
                    str(row["game"]),
                    int(row["level"]),
                    int(row["action_index"]),
                    str(row["state_hash_full"]),
                )
            ].append(row)

    records = []
    excluded = collections.Counter()
    for group_key, rows in sorted(grouped.items()):
        rows = [row for row in rows if not row.get("probe_error")]
        mapped = [
            row
            for row in rows
            if str(row.get("action") or "").upper() in ACTION_MAP
        ]
        positives = sorted(
            {
                ACTION_MAP[str(row["action"]).upper()]
                for row in mapped
                if row.get("effect_class") in POSITIVE_EFFECTS
            }
        )
        valid = sorted(
            {
                ACTION_MAP[str(row["action"]).upper()]
                for row in mapped
            },
            key=("UP", "DOWN", "LEFT", "RIGHT", "SPACE").index,
        )
        if len(valid) < 2:
            excluded["fewer_than_two_actions"] += 1
            continue
        if not positives:
            excluded["no_positive_action"] += 1
            continue
        if len(positives) > 3:
            excluded["more_than_three_positive_actions"] += 1
            continue

        first = rows[0]
        actual = ACTION_MAP.get(
            str(first.get("actual_next_action") or "").upper(),
            "",
        )
        target = actual if actual in positives else positives[0]
        recent = _normalize_recent(first.get("recent_actions"))
        runtime_board = _runtime_board(first["board_ascii"])
        record = {
            "schema_version": 1,
            "record_id": _stable_id("|".join(map(str, group_key)))[:24],
            "game": group_key[0],
            "level": group_key[1],
            "action_index": group_key[2],
            "board_ascii": runtime_board,
            "board_rle": _board_rle(runtime_board),
            "recent_actions": recent,
            "valid_actions": valid,
            "positive_actions": positives,
            "negative_actions": [
                action for action in valid if action not in positives
            ],
            "target_action": target,
            "source_record_ids": sorted(
                str(row["record_id"]) for row in mapped
            ),
        }
        record["prompt"] = _prompt(record)
        records.append(record)
    return records, {
        "source_rows": source_rows,
        "source_groups": len(grouped),
        "eligible_groups": len(records),
        "excluded": dict(sorted(excluded.items())),
        "games": len({record["game"] for record in records}),
        "positive_count_histogram": dict(
            sorted(
                collections.Counter(
                    len(record["positive_actions"]) for record in records
                ).items()
            )
        ),
    }


def build(source: Path, output: Path, *, force: bool = False) -> dict[str, Any]:
    output = output.resolve()
    if output.exists() and not force:
        raise RuntimeError(f"output already exists: {output}")
    records, audit = load_records(source.resolve())
    output.mkdir(parents=True, exist_ok=True)
    with (output / "records.jsonl").open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
    manifest = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": str(source.resolve()),
        "target": (
            "select an action with an observed immediate board/level change"
        ),
        "filter": "1..3 positive actions among observed legal controls",
        "audit": audit,
        "games": sorted({record["game"] for record in records}),
        "claim_boundary": (
            "One-step counterfactual action ranking only. Immediate board "
            "change is not the same as complete-game route progress."
        ),
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output / "README.md").write_text(
        "# ARC3 counterfactual direction dataset v1\n\n"
        "Board-level examples built from official-public one-step control "
        "probes. Each state retains every observed legal control and labels "
        "the actions that immediately changed the board or completed a level.\n\n"
        f"- Source rows: {audit['source_rows']}\n"
        f"- Eligible states: {audit['eligible_groups']}\n"
        f"- Games: {audit['games']}\n"
        f"- Exclusions: {json.dumps(audit['excluded'], sort_keys=True)}\n\n"
        "Immediate change is not equivalent to useful route progress. Training "
        "and evaluation must use game-disjoint splits.\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.source, args.output, force=args.force),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
