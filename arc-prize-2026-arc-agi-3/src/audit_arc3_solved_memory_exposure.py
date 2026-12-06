"""Measure solved-level memory exposure in recorded ARC3 requests."""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = ROOT / "artifacts" / "dev" / "arc3_memory_v3_startup_hardened_v1"
DEFAULT_TOKENIZER_DIR = ROOT / "external" / "models" / "qwen3_1_7b"
DEFAULT_OUTPUT = ROOT / "research" / "ARC3_SOLVED_MEMORY_EXPOSURE_20261029.json"
HEADER = "=== SOLVED LEVELS"
FOOTER = "=== END SOLVED LEVELS ==="


def _message_text(message: dict[str, Any]) -> str:
    content = message.get("content")
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "".join(
        item["text"]
        for item in content
        if isinstance(item, dict) and isinstance(item.get("text"), str)
    )


def _memory_block(messages: list[dict[str, Any]]) -> str | None:
    for message in messages:
        text = _message_text(message)
        start = text.find(HEADER)
        if start < 0:
            continue
        end = text.find(FOOTER, start)
        if end < 0:
            continue
        return text[start : end + len(FOOTER)]
    return None


def _rule_only_block(block: str) -> str:
    """Drop successful action and reasoning traces, retaining rules."""

    return "\n".join(
        line
        for line in block.splitlines()
        if not line.startswith("  Last actions before it cleared")
        and not line.startswith(
            "  Your reasoning in the turn that cleared it:"
        )
    )


def _no_reasoning_block(block: str) -> str:
    return "\n".join(
        line
        for line in block.splitlines()
        if not line.startswith(
            "  Your reasoning in the turn that cleared it:"
        )
    )


def _load_rows(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _stats(values: list[float | int]) -> dict[str, Any]:
    if not values:
        return {
            "count": 0,
            "min": None,
            "median": None,
            "mean": None,
            "max": None,
            "sum": 0,
        }
    return {
        "count": len(values),
        "min": min(values),
        "median": statistics.median(values),
        "mean": round(statistics.mean(values), 6),
        "max": max(values),
        "sum": round(sum(values), 6),
    }


def _tokenizer(path: Path):
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(
        str(path),
        local_files_only=True,
    )


def audit(
    run_dir: Path = DEFAULT_RUN_DIR,
    *,
    tokenizer_dir: Path | None = DEFAULT_TOKENIZER_DIR,
    output: Path = DEFAULT_OUTPUT,
) -> dict[str, Any]:
    tokenizer = _tokenizer(tokenizer_dir) if tokenizer_dir else None
    game_reports = {}
    all_fractions = []
    all_token_counts = []
    all_rule_token_counts = []
    all_no_reasoning_token_counts = []
    all_prompt_tokens = []
    aggregate_chars = []
    aggregate_rule_chars = []
    aggregate_no_reasoning_chars = []
    unique_block_texts: dict[str, str] = {}
    for path in sorted(run_dir.glob("*_requests.jsonl")):
        rows = _load_rows(path)
        requests = sum(row.get("event") == "request" for row in rows)
        responses = sum(row.get("event") == "response" for row in rows)
        memory_blocks = []
        matched = []
        pending = None
        pending_memory = None
        unanswered = 0
        for row in rows:
            if row.get("event") == "request":
                pending = row
                pending_memory = _memory_block(row.get("messages") or [])
            elif row.get("event") == "response" and pending is not None:
                if pending_memory is not None:
                    memory_blocks.append(pending_memory)
                    prompt_tokens = int(
                        (row.get("usage") or {}).get("prompt_tokens") or 0
                    )
                    matched.append((pending_memory, prompt_tokens))
                pending = None
                pending_memory = None
        if pending is not None:
            unanswered += 1
            if pending_memory is not None:
                memory_blocks.append(pending_memory)

        unique_blocks = {
            hashlib.sha256(block.encode("utf-8")).hexdigest()
            for block in memory_blocks
        }
        for block in memory_blocks:
            digest = hashlib.sha256(block.encode("utf-8")).hexdigest()
            unique_block_texts.setdefault(digest, block)
        chars = [len(block) for block in memory_blocks]
        aggregate_chars.extend(chars)
        rule_chars = [len(_rule_only_block(block)) for block in memory_blocks]
        aggregate_rule_chars.extend(rule_chars)
        no_reasoning_chars = [
            len(_no_reasoning_block(block))
            for block in memory_blocks
        ]
        aggregate_no_reasoning_chars.extend(no_reasoning_chars)
        token_values = []
        rule_token_values = []
        no_reasoning_token_values = []
        prompt_token_values = []
        fractions = []
        rule_fractions = []
        for block, prompt_tokens in matched:
            if tokenizer is not None:
                block_tokens = len(
                    tokenizer.encode(
                        block,
                        add_special_tokens=False,
                    )
                )
                rule_tokens = len(
                    tokenizer.encode(
                        _rule_only_block(block),
                        add_special_tokens=False,
                    )
                )
                no_reasoning_tokens = len(
                    tokenizer.encode(
                        _no_reasoning_block(block),
                        add_special_tokens=False,
                    )
                )
                token_values.append(block_tokens)
                rule_token_values.append(rule_tokens)
                no_reasoning_token_values.append(no_reasoning_tokens)
                prompt_token_values.append(prompt_tokens)
                if prompt_tokens > 0:
                    fractions.append(block_tokens / prompt_tokens)
                    rule_fractions.append(rule_tokens / prompt_tokens)
        game_reports[path.name.split("-", 1)[0]] = {
            "file": str(path),
            "requests": requests,
            "responses": responses,
            "unanswered": unanswered,
            "memory_requests": len(memory_blocks),
            "memory_request_fraction": (
                round(len(memory_blocks) / requests, 6) if requests else 0.0
            ),
            "unique_memory_blocks": len(unique_blocks),
            "memory_chars": _stats(chars),
            "rule_only_chars": _stats(rule_chars),
            "no_reasoning_chars": _stats(no_reasoning_chars),
            "memory_tokens": _stats(token_values) if tokenizer else None,
            "rule_only_tokens": (
                _stats(rule_token_values) if tokenizer else None
            ),
            "no_reasoning_tokens": (
                _stats(no_reasoning_token_values) if tokenizer else None
            ),
            "matched_prompt_tokens": (
                _stats(prompt_token_values) if tokenizer else None
            ),
            "memory_token_fraction": (
                _stats(fractions) if tokenizer else None
            ),
            "rule_only_token_fraction": (
                _stats(rule_fractions) if tokenizer else None
            ),
        }
        all_fractions.extend(fractions)
        all_token_counts.extend(token_values)
        all_rule_token_counts.extend(rule_token_values)
        all_no_reasoning_token_counts.extend(no_reasoning_token_values)
        all_prompt_tokens.extend(prompt_token_values)

    total_requests = sum(item["requests"] for item in game_reports.values())
    total_memory = sum(
        item["memory_requests"] for item in game_reports.values()
    )
    total_unique = sum(
        item["unique_memory_blocks"] for item in game_reports.values()
    )
    rule_line_instances = [
        line[len("  Your rule: ") :].strip()
        for block in unique_block_texts.values()
        for line in block.splitlines()
        if line.startswith("  Your rule: ")
    ]
    unique_rule_lines = sorted(set(rule_line_instances))
    payload = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(run_dir),
        "tokenizer_dir": str(tokenizer_dir) if tokenizer_dir else None,
        "summary": {
            "games": len(game_reports),
            "requests": total_requests,
            "memory_requests": total_memory,
            "memory_request_fraction": (
                round(total_memory / total_requests, 6)
                if total_requests
                else 0.0
            ),
            "unique_memory_blocks": total_unique,
            "rule_line_instances": len(rule_line_instances),
            "not_stated_rule_line_instances": sum(
                line == "not stated" for line in rule_line_instances
            ),
            "unique_rule_strings": len(unique_rule_lines),
            "unique_not_stated_rule_strings": sum(
                line == "not stated" for line in unique_rule_lines
            ),
            "memory_chars": _stats(aggregate_chars),
            "rule_only_chars": _stats(aggregate_rule_chars),
            "no_reasoning_chars": _stats(aggregate_no_reasoning_chars),
            "memory_tokens": _stats(all_token_counts) if tokenizer else None,
            "rule_only_tokens": (
                _stats(all_rule_token_counts) if tokenizer else None
            ),
            "no_reasoning_tokens": (
                _stats(all_no_reasoning_token_counts) if tokenizer else None
            ),
            "matched_prompt_tokens": (
                _stats(all_prompt_tokens) if tokenizer else None
            ),
            "memory_token_fraction": (
                _stats(all_fractions) if tokenizer else None
            ),
            "fraction_above_3pct": (
                sum(value > 0.03 for value in all_fractions)
                if tokenizer
                else None
            ),
            "fraction_above_5pct": (
                sum(value > 0.05 for value in all_fractions)
                if tokenizer
                else None
            ),
            "rule_only_token_reduction": (
                round(
                    1
                    - sum(all_rule_token_counts)
                    / max(1, sum(all_token_counts)),
                    6,
                )
                if tokenizer
                else None
            ),
            "no_reasoning_token_reduction": (
                round(
                    1
                    - sum(all_no_reasoning_token_counts)
                    / max(1, sum(all_token_counts)),
                    6,
                )
                if tokenizer
                else None
            ),
        },
        "games": game_reports,
        "claim_boundary": (
            "Observed public dev requests only. Token counts use the local "
            "Qwen3-1.7B tokenizer as a surrogate for Flash-Next; cache reuse "
            "and behavioral value are not inferred from block size alone."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument(
        "--tokenizer-dir",
        type=Path,
        default=DEFAULT_TOKENIZER_DIR,
    )
    parser.add_argument(
        "--no-tokenizer",
        action="store_true",
        help="report character exposure only",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    payload = audit(
        args.run_dir,
        tokenizer_dir=None if args.no_tokenizer else args.tokenizer_dir,
        output=args.output,
    )
    print(
        json.dumps(
            {
                "output": str(args.output),
                "summary": payload["summary"],
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
