"""Build an exact public-route state/action index for development checks."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.arc3_episodic_controller import grid_digest
from src.audit_arc3_optimal_route_rankings import (
    DEFAULT_DATASET,
    _replay_route,
)


DEFAULT_OUTPUT = ROOT / "research" / "ARC3_PUBLIC_ROUTE_STATE_INDEX.json"
CHECKPOINT_DATASETS = (
    ROOT / "datasets" / "arc3_public_counterfactual_v1" / "games",
    ROOT / "datasets" / "arc3_public_click_counterfactual_v1" / "games",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _checkpoint_audit(index: dict[str, str]) -> dict[str, Any]:
    report = {}
    for directory in CHECKPOINT_DATASETS:
        states = {}
        for path in sorted(directory.glob("*.jsonl")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                record = json.loads(line)
                key = (
                    str(record["game"]),
                    int(record["level"]),
                    int(record["checkpoint_offset"]),
                    str(record["state_hash_full"]),
                )
                states[key] = record
        counts = Counter()
        for record in states.values():
            actual = record.get("actual_next_action")
            action = index.get(str(record["state_hash_full"]))
            counts["states"] += 1
            if action is None:
                counts["miss"] += 1
            elif action == actual:
                counts["correct"] += 1
            else:
                counts["wrong"] += 1
        report[directory.parent.name] = dict(counts)
    return report


def build(
    route_dataset: Path,
    *,
    output: Path,
) -> dict[str, Any]:
    routes_path = route_dataset / "all_25_optimal_routes.json"
    routes = list(
        json.loads(routes_path.read_text(encoding="utf-8")).values()
    )
    action_sets: dict[str, Counter[str]] = defaultdict(Counter)
    route_frames = 0
    for route in routes:
        replay = _replay_route(route, route_dataset, set())
        frames = replay["frames"]
        actions = replay["actions"]
        for index in range(len(frames) - 1):
            state_hash = grid_digest(frames[index].tolist())
            action_sets[state_hash][str(actions[index + 1])] += 1
            route_frames += 1
    ambiguous = {
        state_hash: dict(actions)
        for state_hash, actions in action_sets.items()
        if len(actions) > 1
    }
    index = {
        state_hash: next(iter(actions))
        for state_hash, actions in action_sets.items()
        if len(actions) == 1
    }
    audit = _checkpoint_audit(index)
    payload = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "routes": "maoxin123/arc3-25-optimal-solutions",
            "license": "CC-BY-4.0",
            "routes_sha256": _sha256(routes_path),
        },
        "counts": {
            "routes": len(routes),
            "route_frames": route_frames,
            "unique_state_hashes": len(action_sets),
            "unique_action_states": len(index),
            "ambiguous_states": len(ambiguous),
        },
        "checkpoint_audit": audit,
        "ambiguous_states": ambiguous,
        "index": index,
        "claim_boundary": (
            "Exact public-development route reconstruction only. The 25 "
            "official public games are not hidden leaderboard games, so this "
            "index is a local validation/oracle aid and not a hidden-score "
            "candidate."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, separators=(",", ":"), sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {
        "output": str(output),
        "output_sha256": _sha256(output),
        "file_bytes": output.stat().st_size,
        "counts": payload["counts"],
        "checkpoint_audit": audit,
        "claim_boundary": payload["claim_boundary"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--route-dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(
        json.dumps(
            build(
                args.route_dataset.resolve(),
                output=args.output.resolve(),
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
