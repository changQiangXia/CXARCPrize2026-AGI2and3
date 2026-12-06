"""Measure post-context-cut repeats of previously refuted state/actions.

The audit joins recorded request logs (to identify context-token drops) with
event logs (to identify exact border-cropped state/action outcomes).  A
"negative-memory opportunity" is a later execution of the same action from the
same observable game state after that pair previously produced no gameplay
change.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = ROOT / "remote_outputs"
DEFAULT_JSON = ROOT / "research" / "ARC3_NEGATIVE_MEMORY_EXPOSURE_20261031.json"
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_NEGATIVE_MEMORY_EXPOSURE_20261031.md"
)
MIN_TOKEN_DROP = 20_000
MAX_POST_DROP_RATIO = 0.80
BORDER = 4


def _interior(board: Any) -> np.ndarray:
    array = np.asarray(board, dtype=np.int16)
    if array.shape[0] > 2 * BORDER and array.shape[1] > 2 * BORDER:
        return array[BORDER:-BORDER, BORDER:-BORDER]
    return array


def _digest(board: Any) -> str:
    return hashlib.sha256(_interior(board).tobytes()).hexdigest()


def _action_signature(action: str) -> str:
    return " ".join(str(action or "").split()).upper()


def _rows(path: Path) -> Iterable[dict[str, Any]]:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                # Cancelled/Kaggle-truncated runs can leave a partial final
                # JSONL record. Completed records remain usable.
                continue


def context_cuts(request_path: Path) -> list[int]:
    """Return action counters at which the prompt context abruptly shrinks."""
    pending: dict[str, Any] | None = None
    observations: list[tuple[int, int]] = []
    for row in _rows(request_path):
        if row.get("event") == "request":
            pending = row
        elif row.get("event") == "response" and pending is not None:
            usage = row.get("usage") or {}
            tokens = int(usage.get("prompt_tokens") or 0)
            action = int(pending.get("action") or 0)
            if tokens > 0:
                observations.append((action, tokens))
            pending = None
    cuts = []
    previous = None
    for action, tokens in observations:
        if (
            previous is not None
            and previous[1] - tokens >= MIN_TOKEN_DROP
            and tokens / max(1, previous[1]) <= MAX_POST_DROP_RATIO
        ):
            cuts.append(action)
        previous = (action, tokens)
    return sorted(set(cuts))


def audit_run_dir(run_dir: Path) -> dict[str, Any] | None:
    request_paths = sorted(run_dir.glob("*_p0_requests.jsonl"))
    event_paths = sorted(
        (run_dir / "artifacts").glob("*_p0_events.jsonl")
    )
    if not request_paths or not event_paths:
        return None
    requests_by_game = {
        path.name.split("-", 1)[0]: path for path in request_paths
    }
    games = []
    for event_path in event_paths:
        game = event_path.name.split("-", 1)[0]
        request_path = requests_by_game.get(game)
        if request_path is None:
            continue
        cuts = context_cuts(request_path)
        events = [
            row
            for row in _rows(event_path)
            if row.get("type") in {"initial", "action"}
        ]
        if not events:
            continue
        previous_board = np.asarray(events[0].get("board"), dtype=np.int16)
        seen: dict[tuple[int, str, str], dict[str, Any]] = {}
        actions = 0
        exact_noops = 0
        repeats = 0
        refuted_repeats = 0
        post_cut_refuted = 0
        post_cut_effective = 0
        post_cut_game_over = 0
        post_cut_level_complete = 0
        detail_rows = []
        for event in events:
            if event.get("type") != "action":
                previous_board = np.asarray(
                    event.get("board"),
                    dtype=np.int16,
                )
                continue
            if not event.get("action_display"):
                continue
            actions += 1
            action_num = int(event.get("action_num") or actions)
            level = int(event.get("level") or 1)
            action = _action_signature(event["action_display"])
            after_board = np.asarray(event["board"], dtype=np.int16)
            before_hash = _digest(previous_board)
            after_hash = _digest(after_board)
            noop = before_hash == after_hash
            exact_noops += int(noop)
            key = (level, before_hash, action)
            prior = seen.get(key)
            if prior is not None:
                repeats += 1
                if prior["noop"]:
                    refuted_repeats += 1
                    crossing_cuts = [
                        cut
                        for cut in cuts
                        if prior["action_num"] < cut <= action_num
                    ]
                    if crossing_cuts:
                        post_cut_refuted += 1
                        post_cut_effective += int(not noop)
                        post_cut_game_over += int(bool(event.get("game_over")))
                        post_cut_level_complete += int(
                            bool(event.get("level_completed"))
                        )
                        detail_rows.append(
                            {
                                "action_num": action_num,
                                "first_action_num": prior["action_num"],
                                "level": level,
                                "action": action,
                                "crossing_cuts": crossing_cuts,
                                "repeat_noop": noop,
                                "game_over": bool(event.get("game_over")),
                                "level_completed": bool(
                                    event.get("level_completed")
                                ),
                            }
                        )
            else:
                seen[key] = {
                    "action_num": action_num,
                    "noop": noop,
                }
            previous_board = after_board
        games.append(
            {
                "game": game,
                "request_file": str(request_path),
                "event_file": str(event_path),
                "context_cuts": cuts,
                "actions": actions,
                "exact_noops": exact_noops,
                "repeated_state_actions": repeats,
                "refuted_state_action_repeats": refuted_repeats,
                "post_cut_refuted_repeats": post_cut_refuted,
                "post_cut_repeat_effective": post_cut_effective,
                "post_cut_repeat_game_over": post_cut_game_over,
                "post_cut_repeat_level_complete": post_cut_level_complete,
                "post_cut_details": detail_rows,
            }
        )
    if not games:
        return None
    return {
        "run_dir": str(run_dir),
        "games": len(games),
        "requests_with_any_cut": sum(bool(game["context_cuts"]) for game in games),
        "context_cuts": sum(len(game["context_cuts"]) for game in games),
        "actions": sum(game["actions"] for game in games),
        "exact_noops": sum(game["exact_noops"] for game in games),
        "repeated_state_actions": sum(
            game["repeated_state_actions"] for game in games
        ),
        "refuted_state_action_repeats": sum(
            game["refuted_state_action_repeats"] for game in games
        ),
        "post_cut_refuted_repeats": sum(
            game["post_cut_refuted_repeats"] for game in games
        ),
        "post_cut_repeat_effective": sum(
            game["post_cut_repeat_effective"] for game in games
        ),
        "post_cut_repeat_game_over": sum(
            game["post_cut_repeat_game_over"] for game in games
        ),
        "post_cut_repeat_level_complete": sum(
            game["post_cut_repeat_level_complete"] for game in games
        ),
        "details": games,
    }


def build_report(root: Path) -> dict[str, Any]:
    runs = []
    for run_dir in sorted(path for path in root.iterdir() if path.is_dir()):
        result = audit_run_dir(run_dir)
        if result is not None:
            runs.append(result)
    actions = sum(run["actions"] for run in runs)
    opportunities = sum(run["post_cut_refuted_repeats"] for run in runs)
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_root": str(root),
        "configuration": {
            "minimum_prompt_token_drop": MIN_TOKEN_DROP,
            "maximum_post_drop_ratio": MAX_POST_DROP_RATIO,
            "state_identity_border": BORDER,
        },
        "summary": {
            "runs": len(runs),
            "games": sum(run["games"] for run in runs),
            "requests_with_any_cut": sum(
                run["requests_with_any_cut"] for run in runs
            ),
            "context_cuts": sum(run["context_cuts"] for run in runs),
            "actions": actions,
            "exact_noops": sum(run["exact_noops"] for run in runs),
            "repeated_state_actions": sum(
                run["repeated_state_actions"] for run in runs
            ),
            "refuted_state_action_repeats": sum(
                run["refuted_state_action_repeats"] for run in runs
            ),
            "post_cut_refuted_repeats": opportunities,
            "post_cut_opportunity_rate": opportunities / max(1, actions),
            "post_cut_repeat_effective": sum(
                run["post_cut_repeat_effective"] for run in runs
            ),
            "post_cut_repeat_game_over": sum(
                run["post_cut_repeat_game_over"] for run in runs
            ),
            "post_cut_repeat_level_complete": sum(
                run["post_cut_repeat_level_complete"] for run in runs
            ),
            "runs_with_opportunity": sum(
                run["post_cut_refuted_repeats"] > 0 for run in runs
            ),
            "games_with_opportunity": sum(
                game["post_cut_refuted_repeats"] > 0
                for run in runs
                for game in run["details"]
            ),
        },
        "runs": runs,
        "claim_boundary": (
            "Observed request/event traces only. It measures exposure for a "
            "state-grounded negative-memory reminder, not causal score gain or "
            "production-model compliance."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC3 negative-memory exposure audit",
        "",
        f"Recorded: `{report['created_at']}`",
        "",
        "## Method",
        "",
        f"- runs: `{summary['runs']}`",
        f"- game traces: `{summary['games']}`",
        "- join abrupt prompt-token drops with exact event action outcomes",
        f"- state identity: border-cropped by `{BORDER}` pixels",
        "- opportunity: repeat a state/action that previously produced no "
        "interior gameplay change, after a context cut",
        "",
        "## Results",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Context cuts | {summary['context_cuts']} |",
        f"| Actions | {summary['actions']} |",
        f"| Repeated state/actions | {summary['repeated_state_actions']} |",
        f"| Refuted state/action repeats | "
        f"{summary['refuted_state_action_repeats']} |",
        f"| Post-cut refuted repeats | "
        f"{summary['post_cut_refuted_repeats']} |",
        f"| Opportunity rate | "
        f"{summary['post_cut_opportunity_rate']:.6f} |",
        f"| Effective on repeat | {summary['post_cut_repeat_effective']} |",
        f"| Game over on repeat | {summary['post_cut_repeat_game_over']} |",
        f"| Level complete on repeat | "
        f"{summary['post_cut_repeat_level_complete']} |",
        f"| Runs with opportunity | {summary['runs_with_opportunity']} |",
        f"| Games with opportunity | {summary['games_with_opportunity']} |",
        "",
        report["claim_boundary"],
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    args = parser.parse_args()
    report = build_report(args.root)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
