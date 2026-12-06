"""Audit the matched H57 public25 evaluation outputs."""

from __future__ import annotations

import argparse
import json
import random
import re
import statistics
from pathlib import Path
from typing import Any


FINISH_RE = re.compile(r"finish_reason:\s*([^\n]*)")
TOOLS_RE = re.compile(r"tool_call_count:\s*(\d+)")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _summary(
    run_dir: Path,
) -> dict[str, Any]:
    benchmark = _load_json(run_dir / "benchmark.json")
    games = {}
    for run in benchmark.get("game_runs") or []:
        game_id = str(run["game_id"]).split("-", 1)[0]
        games[game_id] = {
            "full_game_id": str(run["game_id"]),
            "score": float(run.get("final_score") or 0.0),
            "levels": int(run.get("levels_completed") or 0),
            "total_levels": int(run.get("number_of_levels") or 0),
            "state": str(run.get("state") or ""),
            "actions": len(run.get("history") or []),
        }

    request_files = sorted(run_dir.glob("*_p0_requests.jsonl"))
    request_responses = 0
    completion_tokens = 0
    length_responses = 0
    length_completion_tokens = 0
    malformed_tool_calls = 0
    for path in request_files:
        for line in path.read_text(
            encoding="utf-8",
            errors="replace",
        ).splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("event") != "response":
                continue
            request_responses += 1
            usage = row.get("usage") or {}
            generated = int(usage.get("completion_tokens") or 0)
            completion_tokens += generated
            if str(row.get("finish_reason") or "").strip() == "length":
                length_responses += 1
                length_completion_tokens += generated

    transcript_files = sorted((run_dir / "transcripts").glob("*.txt"))
    length_zero_tool = 0
    max_reasoning_chars = 0
    for path in transcript_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for chunk in text.split("[MODEL RESPONSE META]")[1:]:
            finish = FINISH_RE.search(chunk)
            tools = TOOLS_RE.search(chunk)
            reasoning = re.search(r"reasoning_chars:\s*(\d+)", chunk)
            if reasoning:
                max_reasoning_chars = max(
                    max_reasoning_chars,
                    int(reasoning.group(1)),
                )
            if (
                finish
                and tools
                and finish.group(1).strip() == "length"
                and int(tools.group(1)) == 0
            ):
                length_zero_tool += 1
        malformed_tool_calls += text.count(
            "tool_call_argument_issues:"
        )

    scores = [game["score"] for game in games.values()]
    return {
        "run_dir": str(run_dir.resolve()),
        "games": games,
        "game_count": len(games),
        "mean_score": statistics.mean(scores) if scores else 0.0,
        "median_score": statistics.median(scores) if scores else 0.0,
        "levels": sum(game["levels"] for game in games.values()),
        "wins": sum(game["state"].lower() == "won" for game in games.values()),
        "actions": sum(game["actions"] for game in games.values()),
        "request_responses": request_responses,
        "completion_tokens": completion_tokens,
        "length_responses": length_responses,
        "length_completion_tokens": length_completion_tokens,
        "length_zero_tool": length_zero_tool,
        "max_reasoning_chars": max_reasoning_chars,
        "malformed_tool_call_sections": malformed_tool_calls,
        "request_files": len(request_files),
        "transcript_files": len(transcript_files),
    }


def _bootstrap_ci(
    deltas: list[float],
    *,
    iterations: int = 20_000,
    seed: int = 0,
) -> tuple[float, float]:
    if not deltas:
        return (0.0, 0.0)
    rng = random.Random(seed)
    means = sorted(
        sum(deltas[rng.randrange(len(deltas))] for _ in deltas)
        / len(deltas)
        for _ in range(iterations)
    )
    return (
        means[int(0.025 * (iterations - 1))],
        means[int(0.975 * (iterations - 1))],
    )


def audit(control_dir: Path, treatment_dir: Path) -> dict[str, Any]:
    control = _summary(control_dir)
    treatment = _summary(treatment_dir)
    common = sorted(set(control["games"]) & set(treatment["games"]))
    missing = sorted(
        set(control["games"]).symmetric_difference(set(treatment["games"]))
    )
    rows = []
    score_deltas = []
    level_deltas = []
    control_wins_lost = []
    for game_id in common:
        left = control["games"][game_id]
        right = treatment["games"][game_id]
        score_delta = right["score"] - left["score"]
        level_delta = right["levels"] - left["levels"]
        score_deltas.append(score_delta)
        level_deltas.append(level_delta)
        if (
            left["state"].lower() == "won"
            and right["state"].lower() != "won"
        ):
            control_wins_lost.append(game_id)
        rows.append(
            {
                "game_id": game_id,
                "control_score": left["score"],
                "treatment_score": right["score"],
                "score_delta": score_delta,
                "control_levels": left["levels"],
                "treatment_levels": right["levels"],
                "level_delta": level_delta,
                "control_state": left["state"],
                "treatment_state": right["state"],
            }
        )
    ci_low, ci_high = _bootstrap_ci(score_deltas)
    mean_delta = statistics.mean(score_deltas) if score_deltas else 0.0
    checks = {
        "both_panels_have_25_games": (
            control["game_count"] == 25
            and treatment["game_count"] == 25
        ),
        "same_25_games": len(common) == 25 and not missing,
        "request_logs_complete": (
            control["request_files"] == 25
            and treatment["request_files"] == 25
        ),
        "transcripts_complete": (
            control["transcript_files"] == 25
            and treatment["transcript_files"] == 25
        ),
        "no_control_win_lost": not control_wins_lost,
        "completed_levels_not_lower": treatment["levels"]
        >= control["levels"],
        "mean_score_improves_at_least_1": mean_delta >= 1.0,
        "bootstrap_lower_bound_positive": ci_low > 0.0,
        "zero_tool_length_not_increased": (
            treatment["length_zero_tool"]
            <= control["length_zero_tool"]
        ),
        "malformed_tool_calls_not_increased": (
            treatment["malformed_tool_call_sections"]
            <= control["malformed_tool_call_sections"]
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "schema_version": 1,
        "evaluation_only": True,
        "control": control,
        "treatment": treatment,
        "delta": {
            "mean_score": mean_delta,
            "median_score": statistics.median(score_deltas)
            if score_deltas
            else 0.0,
            "levels": treatment["levels"] - control["levels"],
            "wins": treatment["wins"] - control["wins"],
            "actions": treatment["actions"] - control["actions"],
            "completion_tokens": treatment["completion_tokens"]
            - control["completion_tokens"],
            "length_zero_tool": treatment["length_zero_tool"]
            - control["length_zero_tool"],
            "bootstrap_ci95": [ci_low, ci_high],
            "improved_games": sum(delta > 0 for delta in score_deltas),
            "tied_games": sum(delta == 0 for delta in score_deltas),
            "regressed_games": sum(delta < 0 for delta in score_deltas),
        },
        "control_wins_lost": control_wins_lost,
        "missing_games": missing,
        "per_game": rows,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "claim_boundary": (
            "One-pass public evaluation only. It is not a hidden-score "
            "estimate and cannot authorize a competition submission."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--treatment", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.control, args.treatment)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["delta"], indent=2, sort_keys=True))
    print("failed", report["failed"])
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
