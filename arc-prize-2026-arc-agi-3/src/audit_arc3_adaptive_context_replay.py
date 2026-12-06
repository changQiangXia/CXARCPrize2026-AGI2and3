"""Replay adaptive budget decisions against recorded memory-v3 requests."""

from __future__ import annotations

import argparse
import json
import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

from src.arc3_adaptive_context_budget import (
    AdaptiveContextConfig,
    AdaptiveContextController,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REQUESTS = (
    ROOT / "remote_outputs" / "memory_candidate_dev_v3_retry"
)
DEFAULT_OUTPUT = (
    ROOT / "research" / "ARC3_ADAPTIVE_CONTEXT_REPLAY_20261029.json"
)
STATIC_BASE_BUDGET = 118_272
STATE_RE = re.compile(
    r"Current state:\s*step\s+(\d+),\s*level\s+(\d+)",
    re.IGNORECASE,
)


def _message_text(message: Any) -> str:
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(
        item.get("text", "")
        for item in content
        if isinstance(item, dict)
        and isinstance(item.get("text"), str)
    )


def _last_state(messages: Any) -> tuple[int | None, int | None]:
    if not isinstance(messages, list):
        return None, None
    for message in reversed(messages):
        match = STATE_RE.search(_message_text(message))
        if match:
            return int(match.group(1)), int(match.group(2))
    return None, None


def _percentile(values: list[int], fraction: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[int((len(ordered) - 1) * fraction)]


def replay_file(
    path: Path,
    *,
    config: AdaptiveContextConfig,
) -> dict[str, Any]:
    controller = AdaptiveContextController(config)
    prompt_tokens: list[int] = []
    image_tokens: list[int] = []
    completion_tokens: list[int] = []
    cached_tokens: list[int] = []
    budgets: list[int] = []
    image_scales: list[int] = []
    levels: set[int] = set()
    records: list[dict[str, Any]] = []
    previous_level: int | None = None
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8", errors="replace").splitlines(),
        start=1,
    ):
        if not line.strip():
            continue
        payload = json.loads(line)
        usage = payload.get("usage")
        if not isinstance(usage, dict):
            continue
        try:
            prompt = max(0, int(usage.get("prompt_tokens") or 0))
            completion = max(
                0,
                int(
                    usage.get("completion_tokens")
                    or usage.get("output_tokens")
                    or 0
                ),
            )
        except (TypeError, ValueError):
            continue
        details = usage.get("prompt_tokens_details") or {}
        try:
            images = max(0, int(details.get("image_tokens") or 0))
        except (TypeError, ValueError, AttributeError):
            images = 0
        try:
            cached = max(0, int(details.get("cached_tokens") or 0))
        except (TypeError, ValueError, AttributeError):
            cached = 0
        step, level = _last_state(payload.get("messages"))
        transition = (
            previous_level is not None
            and level is not None
            and level > previous_level
        )
        if level is not None:
            levels.add(level)
            previous_level = level
        budget_before = controller.budget_tokens
        image_before = controller.image_scale
        controller.observe_usage(
            prompt_tokens=prompt,
            cached_tokens=cached,
        )
        budget, extra_drain = controller.prepare_trim(prompt)
        controller.observe_prompt(
            prompt_tokens=prompt,
            image_tokens=images,
        )
        observation = controller.observe_turn(
            generated_tokens=sum(completion_tokens) + completion,
            elapsed_seconds=1.0,
            level=level,
            level_transition=transition,
            action_num=step,
        )
        prompt_tokens.append(prompt)
        image_tokens.append(images)
        completion_tokens.append(completion)
        cached_tokens.append(cached)
        budgets.append(budget)
        image_scales.append(controller.image_scale)
        records.append(
            {
                "line": line_number,
                "step": step,
                "level": level,
                "level_transition": transition,
                "prompt_tokens": prompt,
                "image_tokens": images,
                "cached_tokens": cached,
                "cache_hit_ratio": cached / prompt if prompt else 0.0,
                "completion_tokens": completion,
                "budget_before": budget_before,
                "budget_after_prepare": budget,
                "budget_after_turn": controller.budget_tokens,
                "extra_drain": extra_drain,
                "image_before": image_before,
                "image_after": controller.image_scale,
                "reason": controller.last_reason,
                "prompt_exceeds_static_budget": prompt > STATIC_BASE_BUDGET,
                "prompt_exceeds_selected_budget": prompt > budget,
            }
        )
    total_images = sum(image_tokens)
    total_prompts = sum(prompt_tokens)
    return {
        "file": path.name,
        "requests": len(prompt_tokens),
        "levels_seen": sorted(levels),
        "max_level": max(levels) if levels else 0,
        "prompt_tokens": {
            "min": min(prompt_tokens) if prompt_tokens else 0,
            "median": int(statistics.median(prompt_tokens))
            if prompt_tokens
            else 0,
            "p90": _percentile(prompt_tokens, 0.90),
            "p95": _percentile(prompt_tokens, 0.95),
            "max": max(prompt_tokens) if prompt_tokens else 0,
            "sum": total_prompts,
        },
        "completion_tokens": sum(completion_tokens),
        "cached_tokens": {
            "sum": sum(cached_tokens),
            "share": (
                sum(cached_tokens) / total_prompts
                if total_prompts
                else 0.0
            ),
        },
        "image_tokens": {
            "sum": total_images,
            "share": (
                total_images / total_prompts if total_prompts else 0.0
            ),
            "max_share": (
                max(
                    (
                        image / prompt
                        for image, prompt in zip(image_tokens, prompt_tokens)
                        if prompt
                    ),
                    default=0.0,
                )
            ),
        },
        "adaptive": {
            "budget_min": min(budgets) if budgets else config.initial_budget_tokens,
            "budget_max": max(budgets) if budgets else config.initial_budget_tokens,
            "budget_last": controller.budget_tokens,
            "budget_changes": sum(
                1
                for before, after in zip(
                    [config.initial_budget_tokens, *budgets[:-1]],
                    budgets,
                )
                if before != after
            ),
            "image_scale_counts": dict(Counter(image_scales)),
            "image_scale_last": controller.image_scale,
            "image_share_ema": controller.image_share_ema,
            "cache_hit_ema": controller.cache_hit_ema,
            "image_downgrades_last_level": (
                controller.image_downgrades_since_progress
            ),
            "prompts_over_static_budget": sum(
                record["prompt_exceeds_static_budget"]
                for record in records
            ),
            "prompts_over_selected_budget": sum(
                record["prompt_exceeds_selected_budget"]
                for record in records
            ),
            "final_reason": controller.last_reason,
        },
        "records": records,
    }


def audit(
    request_dir: Path = DEFAULT_REQUESTS,
    *,
    output: Path | None = None,
) -> dict[str, Any]:
    config = AdaptiveContextConfig.from_env(
        environ={
            "ARC3_ADAPTIVE_CONTEXT_BUDGET": "1",
            "ARC3_ADAPTIVE_CONTEXT_MIN_TOKENS": "65536",
            "ARC3_ADAPTIVE_CONTEXT_MAX_TOKENS": "118272",
            "ARC3_ADAPTIVE_CONTEXT_INITIAL_TOKENS": "106496",
            "ARC3_ADAPTIVE_CONTEXT_STEP_TOKENS": "8192",
            "ARC3_ADAPTIVE_IMAGE_MIN_SCALE": "4",
            "ARC3_ADAPTIVE_IMAGE_MAX_SCALE": "10",
            "ARC3_ADAPTIVE_IMAGE_INITIAL_SCALE": "10",
        },
        base_budget_tokens=STATIC_BASE_BUDGET,
    )
    games = [
        replay_file(path, config=config)
        for path in sorted(request_dir.glob("*_requests.jsonl"))
    ]
    requests = sum(game["requests"] for game in games)
    prompt_sum = sum(game["prompt_tokens"]["sum"] for game in games)
    image_sum = sum(game["image_tokens"]["sum"] for game in games)
    report = {
        "schema_version": 1,
        "request_dir": str(request_dir),
        "games": games,
        "summary": {
            "games": len(games),
            "requests": requests,
            "prompt_tokens": prompt_sum,
            "completion_tokens": sum(
                game["completion_tokens"] for game in games
            ),
            "image_tokens": image_sum,
            "image_share": image_sum / prompt_sum if prompt_sum else 0.0,
            "cached_tokens": sum(
                game["cached_tokens"]["sum"] for game in games
            ),
            "cache_hit_share": (
                sum(game["cached_tokens"]["sum"] for game in games)
                / prompt_sum
                if prompt_sum
                else 0.0
            ),
            "prompts_over_static_budget": sum(
                game["adaptive"]["prompts_over_static_budget"]
                for game in games
            ),
            "prompts_over_selected_budget": sum(
                game["adaptive"]["prompts_over_selected_budget"]
                for game in games
            ),
            "games_reaching_dynamic_image_scale_below_10": sum(
                any(
                    scale < 10
                    for scale in game["adaptive"]["image_scale_counts"]
                )
                for game in games
            ),
        },
        "claim_boundary": (
            "Counterfactual context-control replay over recorded memory-v3 "
            "requests. It measures budget pressure and image-token exposure; "
            "it does not establish a hidden-score gain."
        ),
    }
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--requests", type=Path, default=DEFAULT_REQUESTS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = audit(args.requests, output=args.output)
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
