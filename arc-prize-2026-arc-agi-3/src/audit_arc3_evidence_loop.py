"""Replay recorded ARC3 action streams through the episodic evidence store."""

from __future__ import annotations

import argparse
import json
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from src.arc3_episodic_controller import EpisodicStore


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = ROOT / "remote_outputs" / "safe_noprog_stage0_v3"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_EVIDENCE_LOOP_REPLAY_AUDIT.json"

ACTION_NAMES = {
    "ACTION1": "UP",
    "ACTION2": "DOWN",
    "ACTION3": "LEFT",
    "ACTION4": "RIGHT",
    "ACTION5": "INTERACT",
    "ACTION6": "MOUSE",
    "ACTION7": "UNDO",
}


def _frame(event: dict[str, Any]) -> SimpleNamespace:
    return SimpleNamespace(
        grid=event.get("board") or [],
        step=max(0, int(event.get("action_num") or 0)),
        level=max(1, int(event.get("level") or 1)),
    )


def audit_game(path: Path, store_root: Path) -> dict[str, Any]:
    events = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    action_events = [event for event in events if event.get("type") == "action"]
    history = []
    for event in action_events:
        action = str(
            event.get("action_display")
            or ACTION_NAMES.get(str(event.get("action_name") or ""), "")
        )
        result = {
            "board_changed": bool(event.get("board_changed")),
            "level_completed": bool(event.get("level_completed")),
            "gameplay_changed": event.get("board_changed"),
            "state": event.get("state"),
        }
        history.append(
            SimpleNamespace(
                action=action,
                frame=_frame(event),
                result=result,
            )
        )
    current = history[-1].frame if history else _frame(events[-1])
    store = EpisodicStore(store_root, path.stem)
    report = store.sync(current, history)
    stored = store.load_events()
    evidence_ids = [str(item.get("evidence_id") or "") for item in stored]
    effects = Counter(str(item.get("effect") or "") for item in stored)
    unique_ids = len(set(evidence_ids))
    return {
        "game": path.stem.split("-", 1)[0],
        "source_events": len(events),
        "action_events": len(action_events),
        "stored_transitions": len(stored),
        "unique_evidence_ids": unique_ids,
        "unique_frame_files": len(list(store.frames_dir.glob("*.json"))),
        "effects": dict(sorted(effects.items())),
        "sync_report": {
            key: report.get(key)
            for key in (
                "transition_count",
                "current_level",
                "current_step",
                "current_frame_hash",
                "appended",
            )
        },
        "ok": (
            len(stored) == len(action_events)
            and unique_ids == len(evidence_ids)
            and all(
                str(item.get("evidence_id") or "").startswith("T")
                and item.get("after_frame_hash")
                for item in stored
            )
        ),
    }


def audit(run_dir: Path = DEFAULT_RUN_DIR) -> dict[str, Any]:
    paths = sorted((run_dir / "artifacts").glob("*_p0_events.jsonl"))
    games = []
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for path in paths:
            games.append(audit_game(path, root))
    effect_totals = Counter()
    for game in games:
        effect_totals.update(game["effects"])
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(run_dir.resolve()),
        "games_found": len(games),
        "games_valid": sum(bool(game["ok"]) for game in games),
        "actions_replayed": sum(game["action_events"] for game in games),
        "transitions_stored": sum(
            game["stored_transitions"] for game in games
        ),
        "unique_frame_files": sum(
            game["unique_frame_files"] for game in games
        ),
        "effects": dict(sorted(effect_totals.items())),
        "games": games,
        "ok": bool(games) and all(bool(game["ok"]) for game in games),
        "claim_boundary": (
            "Recorded safe-v3 action traces were replayed through the "
            "episodic store. This validates evidence ingestion, stable IDs, "
            "and frame deduplication, not model adoption or score improvement."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(args.run_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
