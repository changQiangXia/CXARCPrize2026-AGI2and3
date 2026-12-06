"""Fail-closed validation for the expanded anchor state replay."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPLAY = (
    ROOT / "research" / "ARC3_EVENT_ANCHOR_STATE_REPLAY_ALL_20261029.json"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_EVENT_ANCHOR_STATE_REPLAY_VALIDATION_20261029.json"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(
    replay_path: Path = DEFAULT_REPLAY,
    *,
    output: Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    replay_path = replay_path.resolve()
    payload = json.loads(replay_path.read_text(encoding="utf-8"))
    summary = payload.get("summary") or {}
    runs = payload.get("runs") or []
    anchors = payload.get("anchors") or []
    run_ids = [str(item.get("run_id")) for item in runs]
    anchor_ids = [str(item.get("anchor_id")) for item in anchors]
    state_hashes = [
        str(item.get("state_hash_full"))
        for item in anchors
        if item.get("state_hash_full") is not None
    ]
    splits_by_state: dict[str, set[str]] = defaultdict(set)
    for item in anchors:
        state_hash = item.get("state_hash_full")
        if state_hash is not None:
            splits_by_state[str(state_hash)].add(str(item.get("split")))
    event_anchors = [
        item
        for item in anchors
        if item.get("event_state_match") is not None
    ]
    checks = {
        "schema_version": payload.get("schema_version") == 1,
        "scope_all": payload.get("scope") == "all",
        "runs_500": len(runs) == 500,
        "run_ids_unique": len(run_ids) == len(set(run_ids)),
        "anchors_5998": len(anchors) == 5998,
        "anchor_ids_unique": len(anchor_ids) == len(set(anchor_ids)),
        "all_states_captured": len(state_hashes) == len(anchors),
        "summary_states_captured": summary.get("states_captured") == 5998,
        "unique_state_count_correct": (
            summary.get("unique_state_hashes") == len(set(state_hashes))
        ),
        "duplicate_count_correct": (
            summary.get("duplicate_state_rows")
            == len(state_hashes) - len(set(state_hashes))
        ),
        "no_level_mismatches": summary.get("level_mismatches") == 0,
        "all_anchor_levels_match": all(
            item.get("level") == item.get("expected_level")
            for item in anchors
        ),
        "twenty_five_event_runs": len(event_anchors) == 300,
        "event_states_all_match": all(
            item.get("event_state_match") is True
            for item in event_anchors
        ),
        "no_cross_split_state_hash": not any(
            len(splits) > 1 for splits in splits_by_state.values()
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "replay": str(replay_path),
        "replay_sha256": _sha256(replay_path),
        "counts": {
            "runs": len(runs),
            "anchors": len(anchors),
            "unique_state_hashes": len(set(state_hashes)),
            "duplicate_state_rows": len(state_hashes) - len(set(state_hashes)),
            "event_anchors": len(event_anchors),
        },
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "claim_boundary": (
            "Structural and parity validation only; repeated state hashes are "
            "not independent samples."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", type=Path, default=DEFAULT_REPLAY)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.replay, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
