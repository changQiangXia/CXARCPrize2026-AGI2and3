"""Fail-closed validation for the Tufa event-anchor bank."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BANK = ROOT / "research" / "ARC3_TUFA_EVENT_ANCHOR_BANK_20261029.json"
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_EVENT_ANCHOR_BANK_AUDIT_20261029.json"
)
RUN_ID = re.compile(r"^(?P<game>.+):p(?P<pass>\d{2})$")
ANCHOR_ID = re.compile(r"^(?P<game>.+):p(?P<pass>\d{2}):s(?P<step>\d{4})$")
REQUIRED_REASONS = {
    "start",
    "pre_terminal",
    "quantile_20",
    "quantile_40",
    "quantile_60",
    "quantile_80",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(
    bank_path: Path = DEFAULT_BANK,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    bank_path = bank_path.resolve()
    payload = json.loads(bank_path.read_text(encoding="utf-8"))
    runs = payload.get("runs") or []
    anchors = payload.get("anchors") or []
    source = payload.get("source") or {}
    benchmark = Path(source["benchmark"]).resolve()
    benchmark_hash_unchanged = (
        benchmark.is_file()
        and _sha256(benchmark) == source.get("benchmark_sha256")
    )

    run_by_id: dict[str, dict[str, Any]] = {}
    duplicate_run_ids = 0
    malformed_run_ids = []
    for item in runs:
        run_id = str(item.get("run_id") or "")
        duplicate_run_ids += int(run_id in run_by_id)
        run_by_id[run_id] = item
        if RUN_ID.match(run_id) is None:
            malformed_run_ids.append(run_id)

    anchors_by_run: dict[str, list[dict[str, Any]]] = defaultdict(list)
    ids = set()
    duplicate_anchor_ids = 0
    malformed_anchor_ids = []
    invalid_anchor_bounds = []
    invalid_split_assignments = []
    invalid_pass_indices = []
    for item in anchors:
        anchor_id = str(item.get("id") or "")
        duplicate_anchor_ids += int(anchor_id in ids)
        ids.add(anchor_id)
        match = ANCHOR_ID.match(anchor_id)
        if match is None:
            malformed_anchor_ids.append(anchor_id)
            continue
        run_id = (
            f"{match.group('game')}:p{int(match.group('pass')):02d}"
        )
        anchors_by_run[run_id].append(item)
        run = run_by_id.get(run_id)
        if run is None:
            invalid_anchor_bounds.append(anchor_id)
            continue
        action_index = int(item.get("action_index", -1))
        if not 0 <= action_index < int(run["history_events"]):
            invalid_anchor_bounds.append(anchor_id)
        if item.get("split") != run.get("split"):
            invalid_split_assignments.append(anchor_id)
        if int(item.get("pass_index", -1)) != int(run.get("pass_index", -2)):
            invalid_pass_indices.append(anchor_id)

    split_games = payload["coverage"]["split_games"]
    train_games = set(split_games.get("train") or [])
    validation_games = set(split_games.get("validation") or [])
    games = train_games | validation_games
    passes_by_game: dict[str, int] = defaultdict(int)
    for item in runs:
        passes_by_game[str(item["game_id"])] += 1

    missing_required_reason = []
    excessive_anchor_runs = []
    reason_counts = Counter()
    for run_id, run_anchors in anchors_by_run.items():
        if len(run_anchors) > 12:
            excessive_anchor_runs.append(run_id)
        reasons = {
            reason
            for item in run_anchors
            for reason in item.get("reasons") or []
        }
        reason_counts.update(reasons)
        if not REQUIRED_REASONS <= reasons:
            missing_required_reason.append(run_id)

    event_runs = [
        item
        for item in payload.get("event_alignment") or []
        if item.get("available")
    ]
    incomplete_event_alignment = [
        item.get("run_id")
        for item in event_runs
        if not item.get("complete_alignment")
    ]
    counts = payload.get("counts") or {}
    checks = {
        "schema_version": payload.get("schema_version") == 1,
        "benchmark_hash_unchanged": benchmark_hash_unchanged,
        "declared_game_clusters_match": (
            counts.get("game_clusters") == len(games) == 25
        ),
        "declared_runs_match": counts.get("runs") == len(runs) == 500,
        "declared_raw_anchors_match": (
            counts.get("raw_anchors") == len(anchors) == 5998
        ),
        "twenty_passes_per_game": (
            len(passes_by_game) == 25
            and set(passes_by_game.values()) == {20}
        ),
        "split_is_disjoint": not (train_games & validation_games),
        "split_sizes_frozen": (
            len(train_games) == 17 and len(validation_games) == 8
        ),
        "run_ids_unique": duplicate_run_ids == 0,
        "run_ids_well_formed": not malformed_run_ids,
        "anchor_ids_unique": duplicate_anchor_ids == 0,
        "anchor_ids_well_formed": not malformed_anchor_ids,
        "anchors_reference_existing_runs": (
            set(anchors_by_run) <= set(run_by_id)
        ),
        "anchor_bounds_valid": not invalid_anchor_bounds,
        "anchor_split_matches_run": not invalid_split_assignments,
        "anchor_pass_matches_run": not invalid_pass_indices,
        "anchor_cap_respected": not excessive_anchor_runs,
        "required_reasons_every_run": not missing_required_reason,
        "event_logged_runs_twenty_five": len(event_runs) == 25,
        "event_logs_align_completely": not incomplete_event_alignment,
    }
    failed = [name for name, passed in checks.items() if not passed]
    report = {
        "schema_version": 1,
        "bank": str(bank_path),
        "bank_sha256": _sha256(bank_path),
        "counts": {
            "games": len(games),
            "runs": len(runs),
            "anchors": len(anchors),
            "train_games": len(train_games),
            "validation_games": len(validation_games),
            "event_logged_runs": len(event_runs),
        },
        "reasons": dict(sorted(reason_counts.items())),
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "claim_boundary": (
            "Structural validation of a local public-reference sample bank. "
            "Raw anchors remain correlated within each game and are not "
            "hidden-score observations."
        ),
    }
    target = output or DEFAULT_OUTPUT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bank", type=Path, default=DEFAULT_BANK)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = validate(args.bank, output=args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
