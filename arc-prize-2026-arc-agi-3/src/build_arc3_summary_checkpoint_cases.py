"""Build game-clustered summary checkpoints from actual ARC3 dev requests."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REQUESTS = (
    ROOT / "artifacts" / "dev" / "arc3_memory_v3_adaptive_floor_v1"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_SUMMARY_CHECKPOINT_CASES_20261029.json"
)
DEFAULT_TRANSCRIPTS = ROOT / "external" / "tufa_duck_example_run" / "transcripts"
DEFAULT_TRANSCRIPT_OUTPUT = (
    ROOT
    / "research"
    / "ARC3_SUMMARY_TRANSCRIPT_HOLDOUT_CASES_20261029.json"
)
CHECKPOINT_FRACTIONS = (0.25, 0.50, 0.75, 1.0)
TRANSCRIPT_CHECKPOINT_FRACTIONS = (0.75,)
TRANSCRIPT_HOLDOUT_GAMES = 8
MAX_CONTEXT_CHARS = 12_000
MAX_USER_CHARS = 1_200
MAX_ASSISTANT_CHARS = 1_600
MAX_TOOL_CHARS = 1_200

ACTION_TOKEN = re.compile(
    r"\b(?:UP|DOWN|LEFT|RIGHT|SPACE|MOUSE|UNDO|ACTION[1-7])\b"
    r"(?:\(row=\d+,\s*col=\d+\))?"
)
CURRENT_STATE = re.compile(
    r"Current state:\s*step\s*(\d+),\s*level\s*(\d+)",
    re.IGNORECASE,
)
EXECUTED_ACTIONS = re.compile(
    r"Executed actions(?: \(first 10\))?:\s*(.+?)(?:\.|$)",
    re.IGNORECASE,
)
MOUSE_ACTION = re.compile(r"MOUSE\(row=\d+,\s*col=\d+\)")
COORDINATE = re.compile(r"\(\s*\d+\s*,\s*\d+\s*\)")
COUNTER = re.compile(
    r"\b(?:budget|remaining|cooldown|timer)\s*[:=]?\s*\d+(?:\.\d+)?\b",
    re.IGNORECASE,
)
USER_BOILERPLATE_MARKERS = (
    "Only tool:",
    "Only letter-coded board views",
    "Keep tool output compact:",
    "For the most recent change,",
)
TRANSCRIPT_HEADER = re.compile(
    r"^--- analysis_step=(\d+) \| action=(\d+) \|[^\n]*---\n",
    re.MULTILINE,
)


def _shorten(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts = []
    for item in content:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "text" and isinstance(item.get("text"), str):
            parts.append(item["text"])
    return "\n".join(parts)


def _trim_user_text(text: str) -> str:
    cut = len(text)
    for marker in USER_BOILERPLATE_MARKERS:
        index = text.find(marker)
        if index >= 0:
            cut = min(cut, index)
    return _shorten(text[:cut], MAX_USER_CHARS)


def _message_text(message: dict[str, Any]) -> str:
    role = str(message.get("role") or "")
    if role == "user":
        return _trim_user_text(_content_text(message.get("content")))
    if role == "assistant":
        parts = []
        reasoning = message.get("reasoning_content")
        if isinstance(reasoning, str) and reasoning.strip():
            parts.append(_shorten(reasoning, MAX_ASSISTANT_CHARS))
        tool_calls = message.get("tool_calls")
        if isinstance(tool_calls, list):
            for call in tool_calls[:2]:
                if not isinstance(call, dict):
                    continue
                function = call.get("function")
                if not isinstance(function, dict):
                    continue
                arguments = function.get("arguments")
                if isinstance(arguments, str):
                    parts.append(
                        "Tool code: " + _shorten(arguments, 900)
                    )
        return "\n".join(parts)
    if role == "tool":
        raw = _content_text(message.get("content"))
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            return _shorten(raw, MAX_TOOL_CHARS)
        if not isinstance(payload, dict):
            return _shorten(raw, MAX_TOOL_CHARS)
        fields = []
        for key in ("stdout", "error", "function_retention"):
            value = payload.get(key)
            if value:
                fields.append(f"{key}: {_shorten(str(value), 1_000)}")
        return "\n".join(fields)
    return ""


def context_from_messages(messages: list[dict[str, Any]]) -> str:
    selected: list[str] = []
    total = 0
    for message in reversed(messages):
        role = str(message.get("role") or "")
        if role == "system":
            continue
        text = _message_text(message)
        if not text:
            continue
        block = f"[{role.upper()}]\n{text}"
        if selected and total + len(block) + 2 > MAX_CONTEXT_CHARS:
            break
        selected.append(block)
        total += len(block) + 2
    selected.reverse()
    return "\n\n".join(selected)


def _unique(values: list[str]) -> list[str]:
    seen = set()
    result = []
    for value in values:
        normalized = " ".join(value.lower().split())
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        result.append(value)
    return result


def extract_facts(
    context: str,
    messages: list[dict[str, Any]],
) -> list[str]:
    facts: list[str] = []
    latest_user = ""
    for message in reversed(messages):
        if message.get("role") == "user":
            latest_user = _content_text(message.get("content"))
            break
    state_matches = list(CURRENT_STATE.finditer(latest_user))
    state = state_matches[-1] if state_matches else None
    if state:
        facts.extend([f"step {state.group(1)}", f"level {state.group(2)}"])
    action_matches = list(EXECUTED_ACTIONS.finditer(latest_user))
    if action_matches:
        actions = ACTION_TOKEN.findall(action_matches[-1].group(1))
        facts.extend(actions[:3])
    latest_lower = latest_user.lower()
    if "completed the previous level" in latest_lower:
        facts.append("completed the previous level")
    elif "still on the same level" in latest_lower:
        facts.append("still on the same level")
    if "executed no actions" in latest_lower:
        facts.append("executed NO actions")

    reasoning = []
    latest_tool_error = ""
    for message in messages:
        if message.get("role") == "assistant":
            value = message.get("reasoning_content")
            if isinstance(value, str) and value.strip():
                reasoning.append(value)
        elif message.get("role") == "tool":
            raw = _content_text(message.get("content"))
            try:
                payload = json.loads(raw)
            except (TypeError, ValueError):
                payload = {}
            if isinstance(payload, dict) and payload.get("error"):
                latest_tool_error = str(payload["error"])
    if "Traceback" in latest_tool_error:
        facts.append("Traceback")
    recent = "\n".join(reasoning[-2:])
    facts.extend(MOUSE_ACTION.findall(recent)[-2:])
    facts.extend(COORDINATE.findall(recent)[-2:])
    facts.extend(COUNTER.findall(recent)[-2:])
    return _unique(facts)[:10]


def _representative_steps(requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_step: dict[int, dict[str, Any]] = {}
    for request in requests:
        try:
            step = int(request.get("analysis_step"))
        except (TypeError, ValueError):
            continue
        by_step[step] = request
    ordered = [by_step[step] for step in sorted(by_step)]
    if not ordered:
        return []
    indexes = {
        min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * f))))
        for f in CHECKPOINT_FRACTIONS
    }
    return [ordered[index] for index in sorted(indexes)]


def load_requests(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def build_cases(requests_dir: Path = DEFAULT_REQUESTS) -> list[dict[str, Any]]:
    requests_dir = requests_dir.resolve()
    cases: list[dict[str, Any]] = []
    for path in sorted(requests_dir.glob("*_p0_requests.jsonl")):
        game = path.name.split("-", 1)[0]
        requests = [
            row
            for row in load_requests(path)
            if row.get("event") == "request"
        ]
        for request in _representative_steps(requests):
            messages = request.get("messages")
            if not isinstance(messages, list):
                continue
            context = context_from_messages(messages)
            facts = extract_facts(context, messages)
            if len(facts) < 4:
                continue
            step = int(request["analysis_step"])
            cases.append(
                {
                    "id": f"{game}_s{step:03d}",
                    "game": game,
                    "analysis_step": step,
                    "context": context,
                    "facts": facts,
                    "source": _display_path(path),
                }
            )
    return cases


def build_report(requests_dir: Path = DEFAULT_REQUESTS) -> dict[str, Any]:
    requests_dir = requests_dir.resolve()
    cases = build_cases(requests_dir)
    games = sorted({case["game"] for case in cases})
    return {
        "schema_version": 1,
        "source": _display_path(requests_dir),
        "checkpoint_fractions": list(CHECKPOINT_FRACTIONS),
        "max_context_chars": MAX_CONTEXT_CHARS,
        "cases": cases,
        "game_count": len(games),
        "games": games,
        "claim_boundary": (
            "Checkpoint contexts are parsed from the recorded ten-game "
            "adaptive-floor dev run. Repeated checkpoints within one game are "
            "correlated and must be clustered by game."
        ),
    }


def _extract_transcript_user_prompt(section: str) -> str:
    marker = "[USER PROMPT]\n"
    start = section.find(marker)
    if start < 0:
        return ""
    start += len(marker)
    end = section.find("[MODEL RESPONSE META]", start)
    if end < 0:
        end = min(len(section), start + 6_000)
    return _trim_user_text(section[start:end])


def _extract_transcript_thinking(section: str) -> str:
    marker = "[THINKING]\n"
    start = section.rfind(marker)
    if start < 0:
        return ""
    start += len(marker)
    candidates = [
        index
        for token in ("[ASSISTANT]\n", "[TOOL CALL:", "[ANALYZER STATUS]")
        if (index := section.find(token, start)) >= 0
    ]
    end = min(candidates, default=min(len(section), start + 3_000))
    return _shorten(section[start:end], MAX_ASSISTANT_CHARS)


def _extract_transcript_tool_result(section: str) -> str:
    marker = "[TOOL RESULT: python]\n"
    start = section.rfind(marker)
    if start < 0:
        return ""
    start += len(marker)
    end = section.find("\n[ANALYZER STATUS]", start)
    if end < 0:
        end = min(len(section), start + 2_000)
    return _shorten(section[start:end], MAX_TOOL_CHARS)


def load_transcript_messages(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    headers = list(TRANSCRIPT_HEADER.finditer(text))
    messages: list[dict[str, Any]] = []
    for index, header in enumerate(headers):
        end = (
            headers[index + 1].start()
            if index + 1 < len(headers)
            else len(text)
        )
        section = text[header.start() : end]
        user = _extract_transcript_user_prompt(section)
        thinking = _extract_transcript_thinking(section)
        tool = _extract_transcript_tool_result(section)
        if user:
            messages.append(
                {
                    "role": "user",
                    "content": user,
                    "analysis_step": int(header.group(1)),
                }
            )
        if thinking:
            messages.append(
                {
                    "role": "assistant",
                    "reasoning_content": thinking,
                }
            )
        if tool:
            messages.append(
                {
                    "role": "tool",
                    "content": json.dumps({"stdout": tool}),
                }
            )
    return messages


def build_transcript_cases(
    transcripts_dir: Path = DEFAULT_TRANSCRIPTS,
    *,
    checkpoint_fractions: tuple[float, ...] = TRANSCRIPT_CHECKPOINT_FRACTIONS,
) -> list[dict[str, Any]]:
    transcripts_dir = transcripts_dir.resolve()
    fractions = tuple(float(value) for value in checkpoint_fractions)
    if not fractions:
        raise ValueError("at least one transcript checkpoint fraction is required")
    if any(value < 0.0 or value > 1.0 for value in fractions):
        raise ValueError("transcript checkpoint fractions must be in [0, 1]")
    cases = []
    for path in sorted(transcripts_dir.glob("*.txt")):
        game = path.name.split("-", 1)[0]
        messages = load_transcript_messages(path)
        user_messages = [
            index
            for index, message in enumerate(messages)
            if message.get("role") == "user"
        ]
        if not user_messages:
            continue
        selected_indexes = sorted(
            {
                user_messages[
                    min(
                        len(user_messages) - 1,
                        int(round((len(user_messages) - 1) * fraction)),
                    )
                ]
                for fraction in fractions
            }
        )
        for checkpoint_index in selected_indexes:
            checkpoint = messages[checkpoint_index]
            window_start = 0
            seen_users = 0
            for index in range(checkpoint_index, -1, -1):
                if messages[index].get("role") == "user":
                    seen_users += 1
                if seen_users >= 8:
                    window_start = index
                    break
            window = messages[window_start : checkpoint_index + 1]
            context = context_from_messages(window)
            facts = extract_facts(context, window)
            if len(facts) < 4:
                continue
            step = int(checkpoint.get("analysis_step") or checkpoint_index)
            case_id = f"{game}_t{step:03d}"
            if len(fractions) > 1:
                relative_position = user_messages.index(checkpoint_index) / max(
                    1, len(user_messages) - 1
                )
                case_id += f"_f{int(round(relative_position * 100)):02d}"
            cases.append(
                {
                    "id": case_id,
                    "game": game,
                    "analysis_step": step,
                    "transcript_position": (
                        user_messages.index(checkpoint_index)
                        / max(1, len(user_messages) - 1)
                    ),
                    "context": context,
                    "facts": facts,
                    "source": _display_path(path),
                }
            )
    return cases


def _game_splits(
    games: list[str],
    *,
    holdout_games: int = TRANSCRIPT_HOLDOUT_GAMES,
) -> dict[str, str]:
    if holdout_games < 0 or holdout_games > len(games):
        raise ValueError("holdout game count is outside the game set")
    ordered = sorted(
        games,
        key=lambda game: hashlib.sha256(
            f"arc3-summary-expanded-v1:{game}".encode("utf-8")
        ).hexdigest(),
    )
    holdout = set(ordered[:holdout_games])
    return {
        game: ("holdout" if game in holdout else "tune")
        for game in sorted(games)
    }


def build_transcript_report(
    transcripts_dir: Path = DEFAULT_TRANSCRIPTS,
    *,
    checkpoint_fractions: tuple[float, ...] = TRANSCRIPT_CHECKPOINT_FRACTIONS,
    holdout_games: int = TRANSCRIPT_HOLDOUT_GAMES,
) -> dict[str, Any]:
    transcripts_dir = transcripts_dir.resolve()
    cases = build_transcript_cases(
        transcripts_dir,
        checkpoint_fractions=checkpoint_fractions,
    )
    games = sorted({case["game"] for case in cases})
    splits = _game_splits(games, holdout_games=holdout_games)
    for case in cases:
        case["split"] = splits[case["game"]]
    split_counts = {
        split: sum(case["split"] == split for case in cases)
        for split in ("tune", "holdout")
    }
    return {
        "schema_version": 1,
        "source": _display_path(transcripts_dir),
        "checkpoint_fractions": list(checkpoint_fractions),
        "max_context_chars": MAX_CONTEXT_CHARS,
        "cases": cases,
        "game_count": len(games),
        "games": games,
        "splits": splits,
        "split_case_counts": split_counts,
        "claim_boundary": (
            "Game-disjoint summary checkpoints from the public Tufa transcripts. "
            "The transcripts come from a different model and harness, so this "
            "is a summary-prompt transfer test rather than a production result. "
            "Repeated checkpoints within a game remain correlated and must be "
            "clustered by game."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--requests-dir", type=Path, default=DEFAULT_REQUESTS)
    parser.add_argument("--transcripts-dir", type=Path)
    parser.add_argument(
        "--transcript-checkpoint-fractions",
        default="0.75",
        help="comma-separated checkpoint positions in each transcript",
    )
    parser.add_argument(
        "--transcript-holdout-games",
        type=int,
        default=TRANSCRIPT_HOLDOUT_GAMES,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if args.transcripts_dir:
        fractions = tuple(
            float(value.strip())
            for value in args.transcript_checkpoint_fractions.split(",")
            if value.strip()
        )
        report = build_transcript_report(
            args.transcripts_dir,
            checkpoint_fractions=fractions,
            holdout_games=args.transcript_holdout_games,
        )
        if args.output == DEFAULT_OUTPUT:
            args.output = DEFAULT_TRANSCRIPT_OUTPUT
    else:
        report = build_report(args.requests_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "cases": len(report["cases"]),
                "games": report["game_count"],
                "split_case_counts": report["split_case_counts"],
                "output": str(args.output),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
