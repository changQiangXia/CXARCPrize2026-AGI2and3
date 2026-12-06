"""Audit one ARC-AGI-3 development panel against public replicate evidence."""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PUBLIC = ROOT / "research" / "public_audit_100.json"


def _game_id(value: str) -> str:
    return str(value).split("-", 1)[0]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("benchmark", type=Path)
    parser.add_argument("--public", type=Path, default=DEFAULT_PUBLIC)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    benchmark = json.loads(args.benchmark.read_text(encoding="utf-8"))
    public_payload = json.loads(args.public.read_text(encoding="utf-8"))
    public_by_game: dict[str, list[dict]] = defaultdict(list)
    for record in public_payload["records"]:
        public_by_game[record["game_id"]].append(record)

    games = []
    for run in benchmark["game_runs"]:
        game_id = _game_id(run["game_id"])
        public = public_by_game.get(game_id, [])
        public_scores = [float(record["score"]) for record in public]
        public_levels = [int(record["levels_completed"]) for record in public]
        action_counts: dict[str, int] = defaultdict(int)
        for event in run.get("history", []):
            action = event.get("action", {})
            action_counts[str(action.get("id", "UNKNOWN"))] += 1
        games.append(
            {
                "game_id": game_id,
                "full_game_id": run["game_id"],
                "candidate_score": float(run["final_score"]),
                "candidate_levels": int(run["levels_completed"]),
                "number_of_levels": int(run["number_of_levels"]),
                "candidate_actions": len(run.get("history", [])),
                "actions_per_level": run.get("actions_per_level", []),
                "action_counts": dict(sorted(action_counts.items())),
                "candidate_wallclock_seconds": float(
                    run.get("final_wallclock_seconds", 0.0)
                ),
                "public_passes": len(public_scores),
                "public_score_mean": (
                    statistics.mean(public_scores) if public_scores else None
                ),
                "public_score_std": (
                    statistics.pstdev(public_scores)
                    if len(public_scores) > 1
                    else 0.0
                ),
                "public_score_min": min(public_scores) if public_scores else None,
                "public_score_max": max(public_scores) if public_scores else None,
                "public_levels_mean": (
                    statistics.mean(public_levels) if public_levels else None
                ),
            }
        )

    candidate_scores = [game["candidate_score"] for game in games]
    candidate_levels = [game["candidate_levels"] for game in games]
    panel = {
        "games": len(games),
        "mean_score": statistics.mean(candidate_scores) if games else 0.0,
        "median_score": statistics.median(candidate_scores) if games else 0.0,
        "total_levels": sum(candidate_levels),
        "total_actions": sum(game["candidate_actions"] for game in games),
        "total_wallclock_seconds": sum(
            game["candidate_wallclock_seconds"] for game in games
        ),
        "won_games": sum(
            game["candidate_levels"] == game["number_of_levels"]
            for game in games
        ),
    }
    paired = [
        game
        for game in games
        if game["public_score_mean"] is not None
    ]
    panel["games_with_public_baseline"] = len(paired)
    panel["public_mean_score_same_games"] = (
        statistics.mean(game["public_score_mean"] for game in paired)
        if paired
        else None
    )

    report = {"panel": panel, "games": sorted(games, key=lambda x: x["game_id"])}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2) + "\n",
            encoding="utf-8",
        )

    print(
        f"panel games={panel['games']} score={panel['mean_score']:.2f} "
        f"levels={panel['total_levels']} wins={panel['won_games']} "
        f"public_same_games={panel['public_mean_score_same_games']}"
    )
    for game in report["games"]:
        public_mean = game["public_score_mean"]
        public_text = "n/a" if public_mean is None else f"{public_mean:.2f}"
        print(
            f"{game['game_id']:5s} "
            f"candidate={game['candidate_score']:6.2f} "
            f"levels={game['candidate_levels']}/{game['number_of_levels']} "
            f"actions={game['candidate_actions']:3d} "
            f"public={public_text}"
        )
    if args.output:
        print("wrote", args.output)


if __name__ == "__main__":
    main()
