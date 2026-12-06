"""Offline profiling for ARC-AGI-3 model-serving logs and benchmarks.

This module never imports torch or touches the GPU. It turns diagnostics
already emitted by the production SGLang stack into a comparable report that
can be collected before and after a serving change.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


class ProfileError(ValueError):
    """Raised when a serving log or benchmark cannot be interpreted."""


_PREFILL_RE = re.compile(
    r"Prefill batch, #new-seq: (?P<sequences>\d+), "
    r"#new-token: (?P<new_tokens>\d+), "
    r"#cached-token: (?P<cached_tokens>\d+), "
    r"full token usage: (?P<full_usage>[0-9.]+), "
    r"mamba usage: (?P<mamba_usage>[0-9.]+), "
    r"#running-req: (?P<running>\d+), "
    r"#queue-req: (?P<queued>\d+), "
    r"#pending-token: (?P<pending>\d+), "
    r"cuda graph: (?P<cuda_graph>True|False), "
    r"input throughput \(token/s\): (?P<throughput>[0-9.]+)"
)
_DECODE_RE = re.compile(
    r"Decode batch, #running-req: (?P<running>\d+), "
    r"#full token: (?P<full_tokens>\d+), "
    r"full token usage: (?P<full_usage>[0-9.]+), "
    r"mamba num: (?P<mamba_num>\d+), "
    r"mamba usage: (?P<mamba_usage>[0-9.]+), "
    r"accept len: (?P<accept_len>[0-9.]+), "
    r"accept rate: (?P<accept_rate>[0-9.]+), "
    r"cuda graph: (?P<cuda_graph>True|False), "
    r"gen throughput \(token/s\): (?P<throughput>[0-9.]+), "
    r"#queue-req: (?P<queued>\d+)"
)
_REQUEST_RE = re.compile(
    r"ReqTimeStats\(rid=(?P<rid>[^,]+), "
    r"input_len=(?P<input_tokens>\d+), "
    r"cached_input_len=(?P<cached_tokens>\d+), "
    r"output_len=(?P<output_tokens>\d+), "
    r"attempts=(?P<attempts>\d+), "
    r"type=(?P<request_type>[^)]+)\): "
    r"queue_duration=(?P<queue_ms>[0-9.]+)ms, "
    r"initial_prefill_elapsed=(?P<prefill_ms>[0-9.]+)ms, "
    r"post_prefill_elapsed=(?P<post_ms>[0-9.]+)ms, "
    r"forward_duration=(?P<forward_ms>[0-9.]+)ms"
)


def _number(value: str, *, integer: bool = False) -> int | float:
    return int(value) if integer else float(value)


def _stats(values: Iterable[float]) -> dict[str, float | int] | None:
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return None
    count = len(ordered)

    def quantile(fraction: float) -> float:
        index = min(count - 1, max(0, math.ceil((count - 1) * fraction)))
        return ordered[index]

    return {
        "count": count,
        "mean": sum(ordered) / count,
        "median": quantile(0.5),
        "p90": quantile(0.9),
        "p99": quantile(0.99),
        "min": ordered[0],
        "max": ordered[-1],
        "sum": sum(ordered),
    }


def _counter(values: Iterable[int | str]) -> dict[str, int]:
    counts = Counter(values)
    return {
        str(key): counts[key]
        for key in sorted(counts, key=lambda item: (isinstance(item, str), item))
    }


def parse_serve_log(path: Path) -> dict[str, list[dict[str, Any]]]:
    """Parse SGLang prefill, decode, and per-request timing records."""

    path = Path(path)
    if not path.is_file():
        raise ProfileError(f"serve log not found: {path}")
    prefill: list[dict[str, Any]] = []
    decode: list[dict[str, Any]] = []
    requests: list[dict[str, Any]] = []

    for line_number, line in enumerate(
        path.read_text(encoding="utf-8", errors="replace").splitlines(),
        start=1,
    ):
        if match := _PREFILL_RE.search(line):
            prefill.append(
                {
                    "line": line_number,
                    "sequences": _number(match["sequences"], integer=True),
                    "new_tokens": _number(match["new_tokens"], integer=True),
                    "cached_tokens": _number(
                        match["cached_tokens"], integer=True
                    ),
                    "running_requests": _number(
                        match["running"], integer=True
                    ),
                    "queued_requests": _number(
                        match["queued"], integer=True
                    ),
                    "pending_tokens": _number(
                        match["pending"], integer=True
                    ),
                    "cuda_graph": match["cuda_graph"] == "True",
                    "throughput_tokens_s": _number(match["throughput"]),
                    "full_token_usage": _number(match["full_usage"]),
                    "mamba_usage": _number(match["mamba_usage"]),
                }
            )
            continue
        if match := _DECODE_RE.search(line):
            decode.append(
                {
                    "line": line_number,
                    "running_requests": _number(
                        match["running"], integer=True
                    ),
                    "full_tokens": _number(
                        match["full_tokens"], integer=True
                    ),
                    "mamba_slots": _number(
                        match["mamba_num"], integer=True
                    ),
                    "queued_requests": _number(
                        match["queued"], integer=True
                    ),
                    "cuda_graph": match["cuda_graph"] == "True",
                    "throughput_tokens_s": _number(match["throughput"]),
                    "accept_length": _number(match["accept_len"]),
                    "accept_rate": _number(match["accept_rate"]),
                    "full_token_usage": _number(match["full_usage"]),
                    "mamba_usage": _number(match["mamba_usage"]),
                }
            )
            continue
        if match := _REQUEST_RE.search(line):
            requests.append(
                {
                    "line": line_number,
                    "request_id": match["rid"],
                    "input_tokens": _number(
                        match["input_tokens"], integer=True
                    ),
                    "cached_input_tokens": _number(
                        match["cached_tokens"], integer=True
                    ),
                    "output_tokens": _number(
                        match["output_tokens"], integer=True
                    ),
                    "attempts": _number(match["attempts"], integer=True),
                    "request_type": match["request_type"],
                    "queue_ms": _number(match["queue_ms"]),
                    "initial_prefill_ms": _number(match["prefill_ms"]),
                    "post_prefill_ms": _number(match["post_ms"]),
                    "forward_ms": _number(match["forward_ms"]),
                }
            )

    if not prefill and not decode and not requests:
        raise ProfileError(f"no recognizable serving diagnostics in {path}")
    return {"prefill": prefill, "decode": decode, "requests": requests}


def summarize_benchmark(
    path: Path,
    *,
    serve_profile: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Summarize model-call versus zero-token actions in a benchmark."""

    path = Path(path)
    if not path.is_file():
        raise ProfileError(f"benchmark not found: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ProfileError(f"invalid benchmark JSON: {path}") from exc
    games = payload.get("game_runs")
    if not isinstance(games, list):
        raise ProfileError("benchmark is missing game_runs")

    actions: list[dict[str, int | float]] = []
    for game in games:
        previous_seconds = 0.0
        for item in game.get("history") or []:
            wallclock = float(item.get("wallclock_seconds") or 0.0)
            elapsed = max(0.0, wallclock - previous_seconds)
            previous_seconds = wallclock
            actions.append(
                {
                    "elapsed_s": elapsed,
                    "generated_tokens": int(
                        item.get("generated_tokens") or 0
                    ),
                    "uncached_input_tokens": int(
                        item.get("uncached_input_tokens") or 0
                    ),
                }
            )

    model_calls = [
        item for item in actions if int(item["generated_tokens"]) > 0
    ]
    zero_token = [
        item for item in actions if int(item["generated_tokens"]) == 0
    ]
    action_seconds = sum(float(item["elapsed_s"]) for item in actions)
    model_seconds = sum(float(item["elapsed_s"]) for item in model_calls)
    generated_tokens = sum(
        int(item["generated_tokens"]) for item in actions
    )
    benchmark_seconds = None
    if payload.get("start_time") and payload.get("end_time"):
        benchmark_seconds = (
            datetime.fromisoformat(payload["end_time"])
            - datetime.fromisoformat(payload["start_time"])
        ).total_seconds()

    result: dict[str, Any] = {
        "games": len(games),
        "actions": len(actions),
        "model_calls": len(model_calls),
        "zero_token_actions": len(zero_token),
        "generated_tokens": generated_tokens,
        "action_wallclock_seconds": action_seconds,
        "benchmark_wallclock_seconds": benchmark_seconds,
        "model_call_share_of_action_wallclock": (
            model_seconds / action_seconds if action_seconds else None
        ),
        "model_call_seconds": _stats(
            float(item["elapsed_s"]) for item in model_calls
        ),
        "zero_token_seconds": _stats(
            float(item["elapsed_s"]) for item in zero_token
        ),
        "tokens_per_model_call": _stats(
            int(item["generated_tokens"]) for item in model_calls
        ),
        "model_call_tokens_per_second": _stats(
            int(item["generated_tokens"]) / float(item["elapsed_s"])
            for item in model_calls
            if float(item["elapsed_s"]) > 0
        ),
    }
    if serve_profile is not None and serve_profile["requests"]:
        result["serve_forward_seconds"] = (
            sum(item["forward_ms"] for item in serve_profile["requests"])
            / 1000.0
        )
        result["serve_forward_per_benchmark_wallclock"] = (
            result["serve_forward_seconds"] / benchmark_seconds
            if benchmark_seconds
            else None
        )
    return result


def summarize_request_logs(paths: Iterable[Path]) -> dict[str, Any]:
    """Summarize usage records from TAAF request JSONL files."""

    files = sorted({Path(path) for path in paths})
    missing = [path for path in files if not path.is_file()]
    if missing:
        raise ProfileError(
            "request log not found: " + ", ".join(map(str, missing))
        )
    rows: list[dict[str, Any]] = []
    malformed = 0
    for path in files:
        for line in path.read_text(
            encoding="utf-8", errors="replace"
        ).splitlines():
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                malformed += 1
                continue
            usage = payload.get("usage")
            if not isinstance(usage, dict):
                continue
            details = usage.get("prompt_tokens_details") or {}
            if not isinstance(details, dict):
                details = {}
            prompt = int(usage.get("prompt_tokens") or 0)
            completion = int(usage.get("completion_tokens") or 0)
            if not prompt and not completion:
                continue
            rows.append(
                {
                    "prompt_tokens": prompt,
                    "completion_tokens": completion,
                    "cached_input_tokens": int(
                        details.get("cached_tokens") or 0
                    ),
                    "image_tokens": int(
                        details.get("image_tokens") or 0
                    ),
                    "reasoning_tokens": int(
                        usage.get("reasoning_tokens") or 0
                    ),
                    "finish_reason": payload.get("finish_reason"),
                }
            )

    prompt_tokens = sum(row["prompt_tokens"] for row in rows)
    completion_tokens = sum(
        row["completion_tokens"] for row in rows
    )
    return {
        "files": len(files),
        "responses_with_usage": len(rows),
        "malformed_lines": malformed,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cached_input_tokens": sum(
            row["cached_input_tokens"] for row in rows
        ),
        "image_tokens": sum(row["image_tokens"] for row in rows),
        "reasoning_tokens": sum(
            row["reasoning_tokens"] for row in rows
        ),
        "prompt_token_shares": {
            "cached_input": (
                sum(row["cached_input_tokens"] for row in rows)
                / prompt_tokens
                if prompt_tokens
                else None
            ),
            "image": (
                sum(row["image_tokens"] for row in rows) / prompt_tokens
                if prompt_tokens
                else None
            ),
        },
        "reasoning_share_of_completion": (
            sum(row["reasoning_tokens"] for row in rows)
            / completion_tokens
            if completion_tokens
            else None
        ),
        "prompt_tokens_per_response": _stats(
            row["prompt_tokens"] for row in rows
        ),
        "completion_tokens_per_response": _stats(
            row["completion_tokens"] for row in rows
        ),
        "finish_reasons": _counter(
            str(row["finish_reason"])
            for row in rows
        ),
    }


def _configured_graph_shapes(values: Iterable[int]) -> list[int]:
    shapes = sorted({int(value) for value in values if int(value) > 0})
    if not shapes:
        raise ProfileError(
            "at least one configured CUDA-graph batch size is required"
        )
    return shapes


def _decode_by_batch(
    decode: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    output: dict[str, dict[str, Any]] = {}
    for batch_size in sorted(
        {int(item["running_requests"]) for item in decode}
    ):
        rows = [
            item
            for item in decode
            if int(item["running_requests"]) == batch_size
        ]
        output[str(batch_size)] = {
            "samples": len(rows),
            "cuda_graph_samples": sum(
                bool(item["cuda_graph"]) for item in rows
            ),
            "throughput_tokens_s": _stats(
                float(item["throughput_tokens_s"]) for item in rows
            ),
            "accept_length": _stats(
                float(item["accept_length"]) for item in rows
            ),
            "accept_rate": _stats(
                float(item["accept_rate"]) for item in rows
            ),
        }
    return output


def profile_serve_log(
    serve_log: Path,
    *,
    benchmark: Path | None = None,
    request_logs: Iterable[Path] = (),
    configured_graph_bs: Iterable[int] = (1, 2, 4, 7, 8, 9, 10),
) -> dict[str, Any]:
    """Build a stable, serializable acceleration baseline."""

    parsed = parse_serve_log(serve_log)
    prefill = parsed["prefill"]
    decode = parsed["decode"]
    requests = parsed["requests"]
    configured = _configured_graph_shapes(configured_graph_bs)
    request_logs = sorted(Path(path) for path in request_logs)

    total_forward_ms = sum(float(item["forward_ms"]) for item in requests)
    total_prefill_ms = sum(
        float(item["initial_prefill_ms"]) for item in requests
    )
    total_post_ms = sum(
        float(item["post_prefill_ms"]) for item in requests
    )
    total_queue_ms = sum(float(item["queue_ms"]) for item in requests)
    input_tokens = sum(int(item["input_tokens"]) for item in requests)
    cached_tokens = sum(
        int(item["cached_input_tokens"]) for item in requests
    )

    observed_shapes = sorted(
        {int(item["running_requests"]) for item in decode}
    )
    observed_shape_counts = Counter(
        int(item["running_requests"]) for item in decode
    )
    padding = Counter()
    observed_not_configured = [
        value for value in observed_shapes if value not in configured
    ]
    uncovered_observed = []
    for value, sample_count in observed_shape_counts.items():
        next_shape = next(
            (shape for shape in configured if shape >= value), None
        )
        if next_shape is None:
            uncovered_observed.append(value)
            padding[f"{value}->uncovered"] += sample_count
        else:
            padding[f"{value}->{next_shape}"] += sample_count

    report: dict[str, Any] = {
        "format_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": {
            "serve_log": str(Path(serve_log).resolve()),
            "benchmark": (
                str(Path(benchmark).resolve()) if benchmark else None
            ),
            "request_logs": [
                str(path.resolve()) for path in request_logs
            ],
        },
        "requests": {
            "count": len(requests),
            "input_tokens": input_tokens,
            "cached_input_tokens": cached_tokens,
            "cache_hit_rate": (
                cached_tokens / input_tokens if input_tokens else None
            ),
            "output_tokens": sum(
                int(item["output_tokens"]) for item in requests
            ),
            "queue_ms": _stats(
                float(item["queue_ms"]) for item in requests
            ),
            "initial_prefill_ms": _stats(
                float(item["initial_prefill_ms"]) for item in requests
            ),
            "post_prefill_ms": _stats(
                float(item["post_prefill_ms"]) for item in requests
            ),
            "forward_ms": _stats(
                float(item["forward_ms"]) for item in requests
            ),
        },
        "prefill": {
            "samples": len(prefill),
            "new_tokens": sum(
                int(item["new_tokens"]) for item in prefill
            ),
            "cached_tokens": sum(
                int(item["cached_tokens"]) for item in prefill
            ),
            "cuda_graph_samples": sum(
                bool(item["cuda_graph"]) for item in prefill
            ),
            "throughput_tokens_s": _stats(
                float(item["throughput_tokens_s"]) for item in prefill
            ),
            "chunk_sizes": _counter(
                int(item["new_tokens"]) for item in prefill
            ),
        },
        "decode": {
            "samples": len(decode),
            "cuda_graph_samples": sum(
                bool(item["cuda_graph"]) for item in decode
            ),
            "throughput_tokens_s": _stats(
                float(item["throughput_tokens_s"]) for item in decode
            ),
            "accept_length": _stats(
                float(item["accept_length"]) for item in decode
            ),
            "accept_rate": _stats(
                float(item["accept_rate"]) for item in decode
            ),
            "by_batch_size": _decode_by_batch(decode),
        },
        "cuda_graph_shapes": {
            "configured": configured,
            "observed": observed_shapes,
            "observed_not_configured": observed_not_configured,
            "observed_above_graph_cap": uncovered_observed,
            "sample_routes_to_capture_shape": dict(padding),
        },
        "optimization_budget": {
            "initial_prefill_share_of_forward": (
                total_prefill_ms / total_forward_ms
                if total_forward_ms
                else None
            ),
            "post_prefill_share_of_forward": (
                total_post_ms / total_forward_ms
                if total_forward_ms
                else None
            ),
            "queue_share_of_forward": (
                total_queue_ms / total_forward_ms
                if total_forward_ms
                else None
            ),
            "max_request_time_reduction_if_prefill_removed": (
                total_prefill_ms / total_forward_ms
                if total_forward_ms
                else None
            ),
        },
        "caveats": [
            "ReqTimeStats timings overlap when requests are concurrent.",
            "Decode rows are periodic samples, not counts of every decode step.",
            "A batch shape can use a padded CUDA graph even when it is not an exact configured shape.",
        ],
    }
    if benchmark is not None:
        report["benchmark"] = summarize_benchmark(
            benchmark,
            serve_profile=parsed,
        )
    if request_logs:
        report["request_usage"] = summarize_request_logs(request_logs)
    return report


def _percent(value: float | None) -> str:
    return "n/a" if value is None else f"{100.0 * value:.2f}%"


def _metric(
    stats: dict[str, float | int] | None,
    key: str = "median",
    digits: int = 2,
) -> str:
    if not stats:
        return "n/a"
    return f"{float(stats[key]):.{digits}f}"


def render_profile_markdown(report: dict[str, Any]) -> str:
    """Render a compact report suitable for experiment archives."""

    requests = report["requests"]
    prefill = report["prefill"]
    decode = report["decode"]
    budget = report["optimization_budget"]
    benchmark = report.get("benchmark")
    request_usage = report.get("request_usage")
    lines = [
        "# ARC-AGI-3 Serving Profile",
        "",
        f"- Generated: `{report['generated_at']}`",
        f"- Serve log: `{report['sources']['serve_log']}`",
    ]
    if report["sources"].get("benchmark"):
        lines.append(f"- Benchmark: `{report['sources']['benchmark']}`")
    lines += [
        "",
        "## Request timing",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Requests | {requests['count']} |",
        f"| Input tokens | {requests['input_tokens']} |",
        f"| Cache hit rate | {_percent(requests['cache_hit_rate'])} |",
        f"| Median queue | {_metric(requests['queue_ms'])} ms |",
        f"| Median initial prefill | {_metric(requests['initial_prefill_ms'])} ms |",
        f"| Median post-prefill | {_metric(requests['post_prefill_ms'])} ms |",
        f"| Median forward | {_metric(requests['forward_ms'])} ms |",
        "",
        "## Serving path",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Initial-prefill share of forward | {_percent(budget['initial_prefill_share_of_forward'])} |",
        f"| Post-prefill share of forward | {_percent(budget['post_prefill_share_of_forward'])} |",
        f"| Queue share of forward | {_percent(budget['queue_share_of_forward'])} |",
        f"| Prefill CUDA-graph samples | {prefill['cuda_graph_samples']}/{prefill['samples']} |",
        f"| Decode CUDA-graph samples | {decode['cuda_graph_samples']}/{decode['samples']} |",
        f"| Decode median throughput | {_metric(decode['throughput_tokens_s'])} tok/s |",
        f"| Speculative accept length | {_metric(decode['accept_length'], digits=3)} |",
        f"| Speculative accept rate | {_metric(decode['accept_rate'], digits=3)} |",
    ]
    if benchmark:
        lines += [
            "",
            "## Agent benchmark",
            "",
            "| Metric | Value |",
            "|---|---:|",
            f"| Games | {benchmark['games']} |",
            f"| Actions | {benchmark['actions']} |",
            f"| Model-call actions | {benchmark['model_calls']} |",
            f"| Zero-token actions | {benchmark['zero_token_actions']} |",
            f"| Generated tokens | {benchmark['generated_tokens']} |",
            f"| Model-call share of action wallclock | {_percent(benchmark['model_call_share_of_action_wallclock'])} |",
        ]
    if request_usage:
        lines += [
            "",
            "## Request token usage",
            "",
            "| Metric | Value |",
            "|---|---:|",
            f"| Responses with usage | {request_usage['responses_with_usage']} |",
            f"| Prompt tokens | {request_usage['prompt_tokens']} |",
            f"| Completion tokens | {request_usage['completion_tokens']} |",
            f"| Cached prompt share | {_percent(request_usage['prompt_token_shares']['cached_input'])} |",
            f"| Image share of prompt | {_percent(request_usage['prompt_token_shares']['image'])} |",
            f"| Reasoning share of completion | {_percent(request_usage['reasoning_share_of_completion'])} |",
            f"| Length-terminated responses | {request_usage['finish_reasons'].get('length', 0)} |",
        ]
    lines += [
        "",
        "## Decode by batch size",
        "",
        "| Batch | Samples | Median tok/s | Median accept length |",
        "|---:|---:|---:|---:|",
    ]
    for batch_size, row in decode["by_batch_size"].items():
        lines.append(
            f"| {batch_size} | {row['samples']} | "
            f"{_metric(row['throughput_tokens_s'])} | "
            f"{_metric(row['accept_length'], digits=3)} |"
        )
    graph = report["cuda_graph_shapes"]
    lines += [
        "",
        "## CUDA graph shapes",
        "",
        f"- Configured: `{graph['configured']}`",
        f"- Observed: `{graph['observed']}`",
        f"- Observed but not exact configured shapes: `{graph['observed_not_configured']}`",
        "",
        "## Interpretation guard",
        "",
    ]
    lines.extend(f"- {item}" for item in report["caveats"])
    return "\n".join(lines) + "\n"


def _lookup(value: dict[str, Any], path: str) -> float | None:
    current: Any = value
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    if current is None or isinstance(current, bool):
        return None
    try:
        return float(current)
    except (TypeError, ValueError):
        return None


def _derived_metrics(report: dict[str, Any]) -> dict[str, float | None]:
    requests = report["requests"]
    benchmark = report.get("benchmark") or {}
    input_tokens = float(requests.get("input_tokens") or 0)
    output_tokens = float(requests.get("output_tokens") or 0)
    forward_ms = _lookup(requests, "forward_ms.sum")
    model_seconds = _lookup(benchmark, "model_call_seconds.sum")
    generated_tokens = float(benchmark.get("generated_tokens") or 0)
    actions = float(benchmark.get("actions") or 0)
    action_seconds = float(benchmark.get("action_wallclock_seconds") or 0)
    return {
        "request_ms_per_output_token": (
            forward_ms / output_tokens
            if forward_ms is not None and output_tokens
            else None
        ),
        "model_seconds_per_generated_token": (
            model_seconds / generated_tokens
            if model_seconds is not None and generated_tokens
            else None
        ),
        "action_seconds_per_action": (
            action_seconds / actions if actions else None
        ),
        "input_tokens_per_request": (
            input_tokens / float(requests.get("count") or 0)
            if requests.get("count")
            else None
        ),
    }


def compare_serving_profiles(
    control: dict[str, Any],
    treatment: dict[str, Any],
    *,
    workload_tolerance: float = 0.02,
) -> dict[str, Any]:
    """Compare two profiles without treating different workloads as an A/B."""

    if not 0.0 <= workload_tolerance <= 1.0:
        raise ProfileError("workload_tolerance must be in [0, 1]")
    metric_specs = [
        (
            "cache_hit_rate",
            ("requests", "cache_hit_rate"),
            "higher",
        ),
        (
            "initial_prefill_share",
            ("optimization_budget", "initial_prefill_share_of_forward"),
            "lower",
        ),
        (
            "decode_median_tokens_s",
            ("decode", "throughput_tokens_s", "median"),
            "higher",
        ),
        (
            "decode_p90_tokens_s",
            ("decode", "throughput_tokens_s", "p90"),
            "higher",
        ),
        (
            "spec_accept_length",
            ("decode", "accept_length", "median"),
            "higher",
        ),
        (
            "model_call_tokens_s",
            ("benchmark", "model_call_tokens_per_second", "median"),
            "higher",
        ),
        (
            "request_ms_per_output_token",
            ("_derived", "request_ms_per_output_token"),
            "lower",
        ),
        (
            "model_seconds_per_generated_token",
            ("_derived", "model_seconds_per_generated_token"),
            "lower",
        ),
    ]
    control_values = dict(control)
    treatment_values = dict(treatment)
    control_values["_derived"] = _derived_metrics(control)
    treatment_values["_derived"] = _derived_metrics(treatment)

    metrics = []
    for name, path, direction in metric_specs:
        dotted = ".".join(path)
        before = _lookup(control_values, dotted)
        after = _lookup(treatment_values, dotted)
        relative = (
            after / before - 1.0
            if before not in (None, 0.0) and after is not None
            else None
        )
        if relative is None:
            verdict = "unavailable"
        elif abs(relative) <= 1e-12:
            verdict = "unchanged"
        elif (direction == "higher" and relative > 0) or (
            direction == "lower" and relative < 0
        ):
            verdict = "improved"
        else:
            verdict = "regressed"
        metrics.append(
            {
                "name": name,
                "path": dotted,
                "better_direction": direction,
                "control": before,
                "treatment": after,
                "relative_delta": relative,
                "verdict": verdict,
            }
        )

    workload_fields = [
        ("requests.count", ("requests", "count")),
        ("requests.input_tokens", ("requests", "input_tokens")),
        ("requests.output_tokens", ("requests", "output_tokens")),
        ("benchmark.games", ("benchmark", "games")),
        ("benchmark.actions", ("benchmark", "actions")),
        ("benchmark.generated_tokens", ("benchmark", "generated_tokens")),
    ]
    workload = []
    for name, path in workload_fields:
        dotted = ".".join(path)
        before = _lookup(control_values, dotted)
        after = _lookup(treatment_values, dotted)
        relative = (
            after / before - 1.0
            if before not in (None, 0.0) and after is not None
            else None
        )
        workload.append(
            {
                "name": name,
                "control": before,
                "treatment": after,
                "relative_delta": relative,
                "within_tolerance": (
                    relative is not None
                    and abs(relative) <= workload_tolerance
                ),
            }
        )
    comparable = all(
        item["control"] is not None
        and item["treatment"] is not None
        and item["within_tolerance"]
        for item in workload
    )
    return {
        "format_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "workload_tolerance": workload_tolerance,
        "workload": workload,
        "workload_compatible": comparable,
        "claim_boundary": (
            "Only a compatible fixed workload can support a causal speed claim."
            if comparable
            else "Workloads differ; metric deltas are diagnostic and not A/B evidence."
        ),
        "metrics": metrics,
    }


def render_comparison_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ARC-AGI-3 Serving Comparison",
        "",
        f"- Generated: `{report['generated_at']}`",
        f"- Workload compatible: `{report['workload_compatible']}`",
        f"- {report['claim_boundary']}",
        "",
        "| Metric | Control | Treatment | Relative | Verdict |",
        "|---|---:|---:|---:|---|",
    ]
    for item in report["metrics"]:
        control = (
            "n/a"
            if item["control"] is None
            else f"{item['control']:.6g}"
        )
        treatment = (
            "n/a"
            if item["treatment"] is None
            else f"{item['treatment']:.6g}"
        )
        relative = (
            "n/a"
            if item["relative_delta"] is None
            else f"{100.0 * item['relative_delta']:+.2f}%"
        )
        lines.append(
            f"| {item['name']} | {control} | {treatment} | "
            f"{relative} | {item['verdict']} |"
        )
    return "\n".join(lines) + "\n"
