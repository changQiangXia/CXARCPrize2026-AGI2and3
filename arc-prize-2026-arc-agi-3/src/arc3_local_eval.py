"""Evaluate an ARC-AGI-3 benchmark run without contacting Kaggle."""

from __future__ import annotations

import argparse
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PUBLIC = ROOT / "research" / "public_audit_100.json"
DEFAULT_CONTEXT_BUDGET = (116 + 12) * 1024 - 12 * 1024 - 512


def official_rhae(
    levels_completed: int,
    actions_per_level: Iterable[int],
    base_actions_per_level: Iterable[int],
) -> float:
    """Mirror TAAF's level-weighted ARC-AGI-3 score."""
    actions = list(actions_per_level)
    baseline = list(base_actions_per_level)
    if len(baseline) == 0:
        return 0.0
    total_score = 0.0
    total_weight = 0
    max_weight = 0
    for index, human_actions in enumerate(baseline):
        weight = index + 1
        total_weight += weight
        spent = int(actions[index]) if index < len(actions) else 0
        completed = index < int(levels_completed)
        level_score = (
            min(115.0, (float(human_actions) / spent) ** 2 * 100.0)
            if completed and spent > 0
            else 0.0
        )
        if level_score > 0:
            max_weight += weight
        total_score += level_score * weight
    if total_weight == 0:
        return 0.0
    cap = max_weight / total_weight * 100.0
    return min(total_score / total_weight, cap)


def load_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def request_metrics(rows: list[dict]) -> dict:
    responses = [row for row in rows if row.get("event") == "response"]
    usages = [row.get("usage") or {} for row in responses]
    prompt_trace = [
        int(usage.get("prompt_tokens") or 0) for usage in usages
    ]
    prompt_drops = [
        previous - current
        for previous, current in zip(prompt_trace, prompt_trace[1:])
        if current < previous
    ]
    finish_reasons = Counter(
        str(row.get("finish_reason") or "unknown") for row in responses
    )
    return {
        "requests": sum(row.get("event") == "request" for row in rows),
        "responses": len(responses),
        "unanswered_requests": sum(
            row.get("event") == "request" for row in rows
        )
        - len(responses),
        "completion_tokens": sum(
            int(usage.get("completion_tokens") or 0) for usage in usages
        ),
        "reasoning_tokens": sum(
            int(usage.get("reasoning_tokens") or 0) for usage in usages
        ),
        "prompt_tokens": sum(
            int(usage.get("prompt_tokens") or 0) for usage in usages
        ),
        "max_prompt_tokens": max(prompt_trace, default=0),
        "prompt_tokens_trace": prompt_trace,
        "prompt_drop_count": len(prompt_drops),
        "max_prompt_drop": max(prompt_drops, default=0),
        "finish_reasons": dict(sorted(finish_reasons.items())),
    }


def event_metrics(rows: list[dict]) -> dict:
    actions = [row for row in rows if row.get("type") == "action"]
    batch_sizes = Counter(max(1, int(row.get("batch_size") or 1)) for row in actions)
    return {
        "events": len(rows),
        "action_events": len(actions),
        "multi_action_events": sum(
            count for size, count in batch_sizes.items() if size > 1
        ),
        "max_batch_size": max(batch_sizes, default=0),
        "batch_size_counts": {
            str(size): count for size, count in sorted(batch_sizes.items())
        },
        "unchanged_action_events": sum(
            row.get("board_changed") is False for row in actions
        ),
        "level_completed_events": sum(
            bool(row.get("level_completed")) for row in actions
        ),
    }


def public_means(path: Path) -> dict[str, dict]:
    if not path.is_file():
        return {}
    records = json.loads(path.read_text(encoding="utf-8"))["records"]
    grouped: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        grouped[record["game_id"]].append(record)
    result = {}
    for game_id, game_records in grouped.items():
        scores = [float(record["score"]) for record in game_records]
        levels = [int(record["levels_completed"]) for record in game_records]
        result[game_id] = {
            "passes": len(scores),
            "mean_score": statistics.mean(scores),
            "std_score": statistics.pstdev(scores),
            "mean_levels": statistics.mean(levels),
            "scores": scores,
        }
    return result


def gate_diagnostics(run_dir: Path) -> dict:
    """Read the optional DEV-only gate census from run logs."""
    handover_counts = []
    blocked_counts = []
    tail_fade = False
    pattern = re.compile(
        r"gate: (\d+) handovers, (\d+) blocked,"
    )
    for log_path in run_dir.glob("*.log"):
        with log_path.open(encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if "tail fade phase" in line:
                    tail_fade = True
                match = pattern.search(line)
                if match:
                    handover_counts.append(int(match.group(1)))
                    blocked_counts.append(int(match.group(2)))
    return {
        "gate_handovers_reported": max(handover_counts, default=0),
        "gate_blocked_reported": max(blocked_counts, default=0),
        "gate_census_lines": len(handover_counts),
        "tail_fade_observed": tail_fade,
    }


def game_id(value: str) -> str:
    return str(value).split("-", 1)[0]


def evaluate_run(
    run_dir: Path,
    *,
    public_path: Path = DEFAULT_PUBLIC,
    context_budget: int = DEFAULT_CONTEXT_BUDGET,
) -> dict:
    benchmark_path = run_dir / "benchmark.json"
    benchmark = json.loads(benchmark_path.read_text(encoding="utf-8"))
    public = public_means(public_path)
    games = []
    for run in benchmark.get("game_runs", []):
        short_id = game_id(run["game_id"])
        history = run.get("history") or []
        times = [float(event.get("wallclock_seconds") or 0.0) for event in history]
        action_tokens = sum(
            int(event.get("generated_tokens") or 0) for event in history
        ) + int(run.get("final_generated_tokens") or 0)
        request_log = run_dir / f"{run['game_id']}_p{int(run.get('pass_index', 0)) if 'pass_index' in run else 0}_requests.jsonl"
        if not request_log.is_file():
            request_log = run_dir / f"{run['game_id']}_p0_requests.jsonl"
        requests = request_metrics(load_jsonl(request_log))
        events = event_metrics(
            load_jsonl(run_dir / "artifacts" / f"{run['game_id']}_p0_events.jsonl")
        )
        rhae = official_rhae(
            int(run.get("levels_completed") or 0),
            run.get("actions_per_level") or [],
            run.get("base_actions_per_level") or [],
        )
        recorded_score = float(run.get("final_score") or 0.0)
        baseline = public.get(short_id)
        trim_observed = (
            requests["max_prompt_tokens"] >= context_budget
            or (
                requests["max_prompt_tokens"] >= context_budget - 4096
                and requests["max_prompt_drop"] >= 4096
            )
        )
        games.append(
            {
                "game_id": short_id,
                "full_game_id": run["game_id"],
                "state": run.get("state"),
                "rhae": rhae,
                "recorded_rhae": recorded_score,
                "rhae_abs_error": abs(rhae - recorded_score),
                "levels_completed": int(run.get("levels_completed") or 0),
                "number_of_levels": int(run.get("number_of_levels") or 0),
                "actions": len(history),
                "action_per_level": run.get("actions_per_level") or [],
                "base_actions_per_level": run.get("base_actions_per_level") or [],
                "action_attributed_tokens": action_tokens,
                "final_wallclock_seconds": float(
                    run.get("final_wallclock_seconds") or 0.0
                ),
                "first_action_seconds": min(times) if times else None,
                "last_action_seconds": max(times) if times else None,
                "request": requests,
                "event": events,
                "context_budget": context_budget,
                "reached_context_budget": requests["max_prompt_tokens"]
                >= context_budget,
                "context_trim_observed": trim_observed,
                "public": baseline,
            }
        )

    scores = [game["rhae"] for game in games]
    levels = [game["levels_completed"] for game in games]
    positive = [game for game in games if game["rhae"] > 0]
    request_tokens = sum(game["request"]["completion_tokens"] for game in games)
    action_tokens = sum(game["action_attributed_tokens"] for game in games)
    earliest = min(
        (game["first_action_seconds"] for game in games
         if game["first_action_seconds"] is not None),
        default=None,
    )
    first_wave = [
        game for game in games
        if game["first_action_seconds"] is not None
        and (earliest is None or game["first_action_seconds"] - earliest <= 300)
    ]
    delayed = [game for game in games if game not in first_wave]

    def group_summary(group: list[dict]) -> dict:
        return {
            "games": len(group),
            "mean_rhae": statistics.mean(game["rhae"] for game in group)
            if group else None,
            "levels": sum(game["levels_completed"] for game in group),
            "actions": sum(game["actions"] for game in group),
            "completion_tokens": sum(
                game["request"]["completion_tokens"] for game in group
            ),
        }

    gate = gate_diagnostics(run_dir)
    return {
        "run_dir": str(run_dir.resolve()),
        "label": benchmark.get("label"),
        "n_passes": benchmark.get("n_passes"),
        "start_time": benchmark.get("start_time"),
        "end_time": benchmark.get("end_time"),
        "summary": {
            "games": len(games),
            "mean_rhae": statistics.mean(scores) if scores else 0.0,
            "median_rhae": statistics.median(scores) if scores else 0.0,
            "positive_games": len(positive),
            "zero_games": len(games) - len(positive),
            "levels": sum(levels),
            "wins": sum(
                game["levels_completed"] == game["number_of_levels"]
                for game in games
            ),
            "actions": sum(game["actions"] for game in games),
            "action_attributed_tokens": action_tokens,
            "response_completion_tokens": request_tokens,
            "unattributed_completion_tokens": request_tokens - action_tokens,
            "max_rhae_error": max(
                (game["rhae_abs_error"] for game in games), default=0.0
            ),
            "unanswered_requests": sum(
                game["request"]["unanswered_requests"] for game in games
            ),
            "context_trim_observed": any(
                game["context_trim_observed"] for game in games
            ),
            **gate,
        },
        "waves": {
            "first": group_summary(first_wave),
            "delayed": group_summary(delayed),
        },
        "games": sorted(games, key=lambda game: game["game_id"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--public", type=Path, default=DEFAULT_PUBLIC)
    parser.add_argument("--context-budget", type=int, default=DEFAULT_CONTEXT_BUDGET)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate_run(
        args.run_dir,
        public_path=args.public,
        context_budget=args.context_budget,
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2) + "\n",
            encoding="utf-8",
        )
    summary = report["summary"]
    print(
        "games={games} mean={mean_rhae:.3f} median={median_rhae:.3f} "
        "positive={positive_games} levels={levels} actions={actions} "
        "tokens={response_completion_tokens} trim={context_trim_observed}".format(
            **summary
        )
    )
    for game in report["games"]:
        public = game["public"]
        public_mean = "n/a" if public is None else f"{public['mean_score']:.2f}"
        print(
            f"{game['game_id']:4s} rhae={game['rhae']:7.2f} "
            f"levels={game['levels_completed']}/{game['number_of_levels']} "
            f"actions={game['actions']:3d} "
            f"tokens={game['request']['completion_tokens']:7d} "
            f"public={public_mean}"
        )
    if args.output:
        print("wrote", args.output)


if __name__ == "__main__":
    main()
