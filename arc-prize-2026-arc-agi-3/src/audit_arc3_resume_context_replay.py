"""Replay logged ARC3 prompts to quantify resume-context compaction."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = (
    ROOT / "remote_outputs" / "arc3_safe_arbiter_dev_v3_complete"
)
DEFAULT_JSON = (
    ROOT / "research" / "ARC3_RESUME_CONTEXT_REPLAY_20261031.json"
)
DEFAULT_MARKDOWN = (
    ROOT / "research" / "ARC3_RESUME_CONTEXT_REPLAY_20261031.md"
)
SHORT_RESUME = (
    "Your last python snippet executed no actions (it only computed or "
    "inspected state - that is fine). Your tool results above are still "
    "valid: continue from them rather than re-inspecting the board from "
    "scratch."
)


def _json_size(value: Any) -> int:
    return len(
        json.dumps(
            value,
            ensure_ascii=False,
            separators=(",", ":"),
        )
    )


def _content_image_chars(content: Any) -> int:
    if not isinstance(content, list):
        return 0
    return sum(
        _json_size(part)
        for part in content
        if isinstance(part, dict)
        and part.get("type") == "image_url"
    )


def _image_count(content: Any) -> int:
    if not isinstance(content, list):
        return 0
    return sum(
        isinstance(part, dict)
        and part.get("type") == "image_url"
        for part in content
    )


def prune_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        message
        for message in messages
        if "_arc3_control" not in message
    ]


def shorten_control_messages(
    messages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    output = []
    for message in messages:
        if "_arc3_control" not in message:
            output.append(message)
            continue
        shortened = dict(message)
        shortened["content"] = [{"type": "text", "text": SHORT_RESUME}]
        output.append(shortened)
    return output


def _tool_integrity(messages: list[dict[str, Any]]) -> dict[str, int]:
    call_ids = set()
    orphan_tools = 0
    for message in messages:
        role = str(message.get("role") or "")
        if role == "assistant":
            for call in message.get("tool_calls") or []:
                if isinstance(call, dict) and call.get("id"):
                    call_ids.add(str(call["id"]))
        elif role == "tool":
            call_id = str(message.get("tool_call_id") or "")
            if not call_id or call_id not in call_ids:
                orphan_tools += 1
    return {
        "assistant_tool_calls": len(call_ids),
        "orphan_tool_messages": orphan_tools,
    }


def _trim_before_first_non_system_user(
    messages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if not messages:
        return []
    first_user = next(
        (
            index
            for index, message in enumerate(messages[1:], start=1)
            if str(message.get("role") or "") == "user"
        ),
        None,
    )
    if first_user is None:
        return messages[:1]
    return [messages[0], *messages[first_user:]]


def audit_request_file(path: Path) -> dict[str, Any]:
    log_rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        log_rows.append(json.loads(line))

    rows = []
    for index, request in enumerate(log_rows):
        if request.get("event") != "request":
            continue
        response = (
            log_rows[index + 1]
            if index + 1 < len(log_rows)
            and log_rows[index + 1].get("event") == "response"
            else {}
        )
        messages = list(request.get("messages") or [])
        control = [
            message
            for message in messages
            if "_arc3_control" in message
        ]
        pruned = prune_messages(messages)
        pruned_trimmed = _trim_before_first_non_system_user(pruned)
        shortened = shorten_control_messages(messages)
        total_chars = _json_size(messages)
        control_chars = _json_size(control)
        control_image_chars = sum(
            _content_image_chars(message.get("content"))
            for message in control
        )
        control_images = sum(
            _image_count(message.get("content"))
            for message in control
        )
        total_images = sum(
            _image_count(message.get("content"))
            for message in messages
        )
        usage = response.get("usage") or {}
        details = usage.get("prompt_tokens_details") or {}
        prompt_tokens = int(usage.get("prompt_tokens") or 0)
        image_tokens = int(details.get("image_tokens") or 0)
        non_image_tokens = max(0, prompt_tokens - image_tokens)
        non_image_chars = max(0, total_chars - sum(
            _content_image_chars(message.get("content"))
            for message in messages
        ))
        control_text_chars = sum(
            _json_size(message)
            - _content_image_chars(message.get("content"))
            for message in control
        )
        image_share = (
            image_tokens * control_images / total_images
            if total_images
            else 0.0
        )
        text_share = (
            non_image_tokens * control_text_chars / non_image_chars
            if non_image_chars
            else 0.0
        )
        estimated_saved_tokens = min(
            prompt_tokens,
            max(0.0, image_share + text_share),
        )
        full_integrity = _tool_integrity(messages)
        pruned_integrity = _tool_integrity(pruned_trimmed)
        noncontrol = [
            message
            for message in messages
            if "_arc3_control" not in message
        ]
        noncontrol_loss = len(noncontrol) - sum(
            message in pruned for message in noncontrol
        )
        retained_reasoning_chars = sum(
            len(
                str(
                    message.get("reasoning_content")
                    or message.get("reasoning")
                    or ""
                )
            )
            for message in pruned_trimmed
            if str(message.get("role") or "") == "assistant"
        )
        retained_tool_chars = sum(
            len(str(message.get("content") or ""))
            for message in pruned_trimmed
            if str(message.get("role") or "") == "tool"
        )
        rows.append(
            {
                "action": request.get("action"),
                "analysis_step": request.get("analysis_step"),
                "request_index_within_turn": request.get(
                    "request_index_within_turn"
                ),
                "messages": len(messages),
                "control_messages": len(control),
                "control_images": control_images,
                "total_images": total_images,
                "total_chars": total_chars,
                "control_chars": control_chars,
                "pruned_chars": _json_size(pruned),
                "shortened_chars": _json_size(shortened),
                "prompt_tokens": prompt_tokens,
                "cached_tokens": int(
                    details.get("cached_tokens") or 0
                ),
                "image_tokens": image_tokens,
                "estimated_prune_saved_tokens": (
                    estimated_saved_tokens
                ),
                "estimated_pruned_prompt_tokens": max(
                    0.0,
                    prompt_tokens - estimated_saved_tokens,
                ),
                "response_recorded": bool(response),
                "noncontrol_messages": len(noncontrol),
                "noncontrol_loss": noncontrol_loss,
                "control_non_user_roles": sum(
                    str(message.get("role") or "") != "user"
                    for message in control
                ),
                "full_orphan_tool_messages": full_integrity[
                    "orphan_tool_messages"
                ],
                "pruned_orphan_tool_messages": pruned_integrity[
                    "orphan_tool_messages"
                ],
                "retained_assistant_tool_calls": pruned_integrity[
                    "assistant_tool_calls"
                ],
                "retained_reasoning_chars": retained_reasoning_chars,
                "retained_tool_chars": retained_tool_chars,
            }
        )

    rows.sort(
        key=lambda row: (
            int(row.get("action") or 0),
            int(row.get("analysis_step") or 0),
            int(row.get("request_index_within_turn") or 0),
        )
    )
    paired = [row for row in rows if row["response_recorded"]]
    full_tokens = sum(row["prompt_tokens"] for row in paired)
    saved_tokens = sum(
        row["estimated_prune_saved_tokens"] for row in paired
    )
    return {
        "file": str(path),
        "game": path.name[:4],
        "requests": len(rows),
        "responses": len(paired),
        "resume_requests": sum(
            int(row["request_index_within_turn"] or 1) > 1
            for row in rows
        ),
        "control_messages": sum(
            row["control_messages"] for row in rows
        ),
        "control_images": sum(row["control_images"] for row in rows),
        "total_chars": sum(row["total_chars"] for row in rows),
        "control_chars": sum(row["control_chars"] for row in rows),
        "estimated_prompt_tokens": full_tokens,
        "estimated_prune_saved_tokens": saved_tokens,
        "estimated_prune_saved_fraction": (
            saved_tokens / full_tokens if full_tokens else 0.0
        ),
        "prompts_over_80k": sum(
            row["prompt_tokens"] >= 80_000 for row in paired
        ),
        "prompts_over_100k": sum(
            row["prompt_tokens"] >= 100_000 for row in paired
        ),
        "pruned_prompts_over_80k": sum(
            row["estimated_pruned_prompt_tokens"] >= 80_000
            for row in paired
        ),
        "pruned_prompts_over_100k": sum(
            row["estimated_pruned_prompt_tokens"] >= 100_000
            for row in paired
        ),
        "noncontrol_message_loss": sum(
            row["noncontrol_loss"] for row in rows
        ),
        "control_non_user_roles": sum(
            row["control_non_user_roles"] for row in rows
        ),
        "full_orphan_tool_messages": sum(
            row["full_orphan_tool_messages"] for row in rows
        ),
        "pruned_orphan_tool_messages": sum(
            row["pruned_orphan_tool_messages"] for row in rows
        ),
        "retained_assistant_tool_calls": sum(
            row["retained_assistant_tool_calls"] for row in rows
        ),
        "request_rows": rows,
    }


def audit(run_dir: Path = DEFAULT_RUN_DIR) -> dict[str, Any]:
    files = sorted(run_dir.glob("*_p0_requests.jsonl"))
    if not files:
        raise FileNotFoundError(
            f"no request logs found under {run_dir}"
        )
    games = [audit_request_file(path) for path in files]
    full_tokens = sum(game["estimated_prompt_tokens"] for game in games)
    saved_tokens = sum(
        game["estimated_prune_saved_tokens"] for game in games
    )
    return {
        "schema_version": 1,
        "run_dir": str(run_dir),
        "summary": {
            "games": len(games),
            "requests": sum(game["requests"] for game in games),
            "responses": sum(game["responses"] for game in games),
            "resume_requests": sum(
                game["resume_requests"] for game in games
            ),
            "control_messages": sum(
                game["control_messages"] for game in games
            ),
            "control_images": sum(
                game["control_images"] for game in games
            ),
            "total_chars": sum(
                game["total_chars"] for game in games
            ),
            "control_chars": sum(
                game["control_chars"] for game in games
            ),
            "estimated_prompt_tokens": full_tokens,
            "estimated_prune_saved_tokens": saved_tokens,
            "estimated_prune_saved_fraction": (
                saved_tokens / full_tokens if full_tokens else 0.0
            ),
            "prompts_over_80k": sum(
                game["prompts_over_80k"] for game in games
            ),
            "prompts_over_100k": sum(
                game["prompts_over_100k"] for game in games
            ),
            "pruned_prompts_over_80k": sum(
                game["pruned_prompts_over_80k"] for game in games
            ),
            "pruned_prompts_over_100k": sum(
                game["pruned_prompts_over_100k"] for game in games
            ),
            "noncontrol_message_loss": sum(
                game["noncontrol_message_loss"] for game in games
            ),
            "control_non_user_roles": sum(
                game["control_non_user_roles"] for game in games
            ),
            "full_orphan_tool_messages": sum(
                game["full_orphan_tool_messages"] for game in games
            ),
            "pruned_orphan_tool_messages": sum(
                game["pruned_orphan_tool_messages"] for game in games
            ),
            "retained_assistant_tool_calls": sum(
                game["retained_assistant_tool_calls"] for game in games
            ),
        },
        "games": games,
        "claim_boundary": (
            "This is an offline transformation of logged prompts. It "
            "quantifies removable duplicate resume text and images but does "
            "not prove that the production model chooses the same actions "
            "after pruning."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# ARC3 Resume-Context Replay",
        "",
        f"- Run: `{report['run_dir']}`",
        f"- Games: `{summary['games']}`",
        f"- Requests / responses: `{summary['requests']}` / "
        f"`{summary['responses']}`",
        f"- Resume requests: `{summary['resume_requests']}`",
        f"- Resume control messages: `{summary['control_messages']}`",
        f"- Resume images in logged contexts: "
        f"`{summary['control_images']}`",
        f"- Control-character share: "
        f"`{summary['control_chars'] / max(1, summary['total_chars']):.3f}`",
        f"- Estimated prompt-token saving from pruning: "
        f"`{summary['estimated_prune_saved_fraction']:.3f}`",
        f"- Prompts over 100k tokens: "
        f"`{summary['prompts_over_100k']} -> "
        f"{summary['pruned_prompts_over_100k']}`",
        f"- Non-control messages lost: "
        f"`{summary['noncontrol_message_loss']}`",
        f"- Control messages with non-user role: "
        f"`{summary['control_non_user_roles']}`",
        f"- Orphan tool results before / after prune: "
        f"`{summary['full_orphan_tool_messages']}` / "
        f"`{summary['pruned_orphan_tool_messages']}`",
        f"- Assistant tool calls retained after prune: "
        f"`{summary['retained_assistant_tool_calls']}`",
        "",
        "## Per game",
        "",
        "| Game | Requests | Resume requests | Control messages | "
        "Control images | Token saving | Prompts >100k | Pruned >100k |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for game in report["games"]:
        lines.append(
            f"| `{game['game']}` | {game['requests']} | "
            f"{game['resume_requests']} | {game['control_messages']} | "
            f"{game['control_images']} | "
            f"{game['estimated_prune_saved_fraction']:.3f} | "
            f"{game['prompts_over_100k']} | "
            f"{game['pruned_prompts_over_100k']} |"
        )
    lines.extend(
        [
            "",
            "The only control kind present in these logs is `resume`. "
            "Pruning removes scheduling restatements and duplicate unchanged "
            "board images while retaining assistant reasoning, tool calls, "
            "tool results, and executed-action summaries. The token figures "
            "are estimates from recorded usage and character shares.",
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--output-markdown",
        type=Path,
        default=DEFAULT_MARKDOWN,
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = audit(args.run_dir)
    args.output_json.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    args.output_markdown.write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
