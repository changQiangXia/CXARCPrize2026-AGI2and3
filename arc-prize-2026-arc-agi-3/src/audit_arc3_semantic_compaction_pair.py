"""Compare matched H58/H59 runs and audit rolling-summary behavior."""

from __future__ import annotations

import argparse
import json
import re
import statistics
from pathlib import Path
from typing import Any


_MEAN_SCORE_RE = re.compile(r"^mean score:\s*([0-9.]+)\s*$", re.MULTILINE)
_TOTAL_ACTIONS_RE = re.compile(
    r"^total actions:\s*(\d+)\s*$",
    re.MULTILINE,
)
_TOTAL_TOKENS_RE = re.compile(
    r"^total tokens:\s*(\d+)\s*$",
    re.MULTILINE,
)
_GAME_RE = re.compile(
    r"^\s+([a-z0-9]+(?:-[a-z0-9]+)+): "
    r"score=([0-9.]+), levels=([0-9.]+)/([0-9.]+), "
    r"actions=(\d+), tokens=(\d+)\s*$",
    re.MULTILINE,
)
_SUMMARY_SECTION_RE = re.compile(
    r"(?ms)^\[ROLLING SUMMARY(?: SALVAGED)?\]\n(.*?)(?=\n\[[A-Z ]+\]|\Z)"
)


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _single_match(pattern: re.Pattern[str], text: str, name: str) -> float:
    match = pattern.search(text)
    if match is None:
        raise ValueError(f"missing {name}")
    return float(match.group(1))


def parse_run_summary(run_dir: Path) -> dict[str, Any]:
    text = _read_text(run_dir / "summary.txt")
    if not text:
        raise ValueError(f"missing summary.txt under {run_dir}")
    games: dict[str, dict[str, Any]] = {}
    for match in _GAME_RE.finditer(text):
        games[match.group(1)] = {
            "score": float(match.group(2)),
            "levels": float(match.group(3)),
            "total_levels": float(match.group(4)),
            "actions": int(match.group(5)),
            "tokens": int(match.group(6)),
        }
    if not games:
        raise ValueError(f"no per-game rows in {run_dir / 'summary.txt'}")
    return {
        "run_dir": str(run_dir.resolve()),
        "mean_score": _single_match(_MEAN_SCORE_RE, text, "mean score"),
        "total_actions": int(
            _single_match(_TOTAL_ACTIONS_RE, text, "total actions")
        ),
        "total_tokens": int(
            _single_match(_TOTAL_TOKENS_RE, text, "total tokens")
        ),
        "games": games,
    }


def audit_summary_events(run_dir: Path) -> dict[str, Any]:
    transcript_text = "\n".join(
        _read_text(path)
        for path in sorted((run_dir / "transcripts").glob("*.txt"))
    )
    log_text = "\n".join(
        _read_text(path)
        for path in sorted(run_dir.glob("*.log"))
    )
    accepted = len(
        re.findall(r"(?m)^\[ROLLING SUMMARY\]$", transcript_text)
    )
    salvaged = len(
        re.findall(
            r"(?m)^\[ROLLING SUMMARY SALVAGED\]$",
            transcript_text,
        )
    )
    rejected = len(
        re.findall(
            r"(?m)^\[ROLLING SUMMARY REJECTED\]$",
            transcript_text,
        )
    )
    status_count = transcript_text.count("rolling_summary:")
    truncated = transcript_text.count("[TRUNCATED]")
    failed = (
        log_text.count("rolling summary request failed")
        + log_text.count("rolling summary came back empty")
        + len(
            re.findall(
                r"rolling summary produced \d+ chars of reasoning",
                log_text,
            )
        )
        + log_text.count("text too short to use")
    )
    summaries = [
        match.group(1).strip()
        for match in _SUMMARY_SECTION_RE.finditer(transcript_text)
    ]
    summary_lengths = [len(summary) for summary in summaries]
    field_patterns = {
        "level_or_action": r"\b(?:level|action)s?\b",
        "verified_evidence": (
            r"\b(?:verified|confirmed|established|evidence)\b"
        ),
        "refuted": r"\b(?:refuted|ruled out|unsafe|failed)\b",
        "hypotheses": r"\b(?:hypothes\w*|uncertain|alternatives?)\b",
        "plan_or_probes": r"\b(?:plan|probes?|next)\b",
        "budget_or_counters": (
            r"\b(?:budget|counter|cooldown|remaining|irreversible)\b"
        ),
        "observation_vs_assumption": (
            r"\b(?:observed|observations?|assumptions?|assumed)\b"
        ),
    }
    field_coverage = {
        name: sum(
            bool(re.search(pattern, summary, re.IGNORECASE))
            for summary in summaries
        )
        for name, pattern in field_patterns.items()
    }
    return {
        "accepted_summaries": accepted + salvaged,
        "clean_summaries": accepted,
        "salvaged_summaries": salvaged,
        "rejected_summaries": rejected,
        "summary_status_records": status_count,
        "truncated_summary_statuses": truncated,
        "failed_or_empty_summary_attempts": failed,
        "summary_text_count": len(summaries),
        "summary_text_lengths": summary_lengths,
        "summary_text_length_median": (
            statistics.median(summary_lengths) if summary_lengths else None
        ),
        "summary_field_coverage": field_coverage,
        "transcript_files": len(
            list((run_dir / "transcripts").glob("*.txt"))
        ),
    }


def audit_replacement_requests(run_dir: Path) -> dict[str, Any]:
    request_files = sorted(run_dir.glob("*_requests.jsonl"))
    requests_seen = 0
    summary_pair_requests = 0
    bounded_summary_pair_requests = 0
    minimum_bound = None
    for path in request_files:
        for line in _read_text(path).splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("event") != "request":
                continue
            requests_seen += 1
            messages = record.get("messages") or []
            summary_indexes = [
                index
                for index, message in enumerate(messages)
                if isinstance(message, dict)
                and message.get("_arc3_control") == "summary"
            ]
            has_pair = any(
                right == left + 1
                for left, right in zip(
                    summary_indexes,
                    summary_indexes[1:],
                )
            )
            if not has_pair:
                continue
            summary_pair_requests += 1
            if len(messages) <= 4:
                bounded_summary_pair_requests += 1
                minimum_bound = (
                    len(messages)
                    if minimum_bound is None
                    else min(minimum_bound, len(messages))
                )
    return {
        "request_files": len(request_files),
        "requests_seen": requests_seen,
        "summary_pair_requests": summary_pair_requests,
        "bounded_summary_pair_requests": bounded_summary_pair_requests,
        "minimum_bounded_message_count": minimum_bound,
    }


def _fatal_markers(run_dir: Path) -> list[str]:
    texts = [
        _read_text(path)
        for path in sorted(run_dir.glob("*.log"))
    ]
    text = "\n".join(texts)
    markers = [
        marker
        for marker in (
            "CUDA out of memory",
            "torch.OutOfMemoryError",
            "worker crashed",
            "Traceback (most recent call last)",
        )
        if marker in text
    ]
    return markers


def audit_pair(
    control_dir: Path,
    treatment_dir: Path,
    *,
    require_replacement: bool = False,
    require_structured_summary: bool = False,
) -> dict[str, Any]:
    control = parse_run_summary(control_dir)
    treatment = parse_run_summary(treatment_dir)
    control_games = control["games"]
    treatment_games = treatment["games"]
    common_games = sorted(set(control_games) & set(treatment_games))
    missing_control = sorted(set(treatment_games) - set(control_games))
    missing_treatment = sorted(set(control_games) - set(treatment_games))
    per_game = []
    lost_wins = []
    for game_id in common_games:
        control_game = control_games[game_id]
        treatment_game = treatment_games[game_id]
        score_delta = treatment_game["score"] - control_game["score"]
        level_delta = treatment_game["levels"] - control_game["levels"]
        if control_game["score"] >= 100.0 and treatment_game["score"] < 100.0:
            lost_wins.append(game_id)
        per_game.append(
            {
                "game_id": game_id,
                "control": control_game,
                "treatment": treatment_game,
                "score_delta": score_delta,
                "level_delta": level_delta,
            }
        )
    summary_events = audit_summary_events(treatment_dir)
    replacement_requests = audit_replacement_requests(treatment_dir)
    control_fatal = _fatal_markers(control_dir)
    treatment_fatal = _fatal_markers(treatment_dir)
    mean_delta = treatment["mean_score"] - control["mean_score"]
    level_delta = sum(
        game["treatment"]["levels"] - game["control"]["levels"]
        for game in per_game
    )
    checks = {
        "same_complete_panel": (
            bool(common_games)
            and not missing_control
            and not missing_treatment
        ),
        "summaries_accepted": summary_events["accepted_summaries"] > 0,
        "completed_levels_not_lower": level_delta >= 0.0,
        "no_existing_full_win_lost": not lost_wins,
        "no_treatment_fatal_marker": not treatment_fatal,
        "summary_diagnostics_present": (
            summary_events["transcript_files"] > 0
            and summary_events["summary_status_records"] > 0
        ),
    }
    if require_replacement:
        checks["history_replacement_observed"] = (
            replacement_requests["bounded_summary_pair_requests"] > 0
        )
    if require_structured_summary:
        checks["structured_summary_fields_observed"] = all(
            count > 0
            for count in summary_events["summary_field_coverage"].values()
        )
    failed = [name for name, passed in checks.items() if not passed]
    return {
        "schema_version": 1,
        "control": control,
        "treatment": treatment,
        "summary_events": summary_events,
        "replacement_requests": replacement_requests,
        "replacement_required": require_replacement,
        "structured_summary_required": require_structured_summary,
        "control_fatal_markers": control_fatal,
        "treatment_fatal_markers": treatment_fatal,
        "missing_control_games": missing_control,
        "missing_treatment_games": missing_treatment,
        "mean_score_delta": mean_delta,
        "completed_level_delta": level_delta,
        "lost_full_wins": lost_wins,
        "per_game": per_game,
        "checks": checks,
        "failed": failed,
        "ok": not failed,
        "claim_boundary": (
            "Matched local dev diagnostics only. A positive result does not "
            "establish hidden-score generalization."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--treatment", type=Path, required=True)
    parser.add_argument("--require-replacement", action="store_true")
    parser.add_argument(
        "--require-structured-summary",
        action="store_true",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit_pair(
        args.control,
        args.treatment,
        require_replacement=args.require_replacement,
        require_structured_summary=args.require_structured_summary,
    )
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text)
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
