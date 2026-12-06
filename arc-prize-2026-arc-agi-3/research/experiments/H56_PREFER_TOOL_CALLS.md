# H56: Prefer Tool Calls Over Silent Reasoning

Registered at `2026-10-29 Asia/Shanghai`.

## Measured failure mode

The adaptive-floor v1 transcripts contain:

- 5 `finish_reason=length` responses with zero tool calls;
- one length-truncated response with 35,783 reasoning characters;
- the control arm contains 7 length-truncated zero-tool responses.

These turns spend wall-clock and generate tokens without inspecting state or
executing an in-game action.

## Mechanism

The patched harness already contains an off-by-default prompt line controlled
by `ARC3_PREFER_TOOL_CALLS`:

> Reading and computing cost nothing; only `action(...)` spends the level
> budget. When unsure, prefer another tool call over more reasoning: the code
> answers what the reasoning would only guess at, and running it is faster than
> thinking your way to the same answer.

## Candidate

- Directory: `kaggle_kernels/arc3_adaptive_floor_prefer_tools/`
- Kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor-prefer-tools`
- Notebook SHA-256:
  `c0081cc06335b67c65da9a17f5fe555339896deef481269d31f858a12986c1c7`
- Control: adaptive-floor v1
- Single treatment: `ARC3_PREFER_TOOL_CALLS=1`
- Only title and activation cell differ; no source/model/scheduler/vision
  change

The frozen patched TAAF module was imported with the same environment flag and
`_build_system_prompt()` contained the new line exactly once.

## Pre-registered evaluation

- Exact ten-game matched control.
- Primary telemetry:
  - length-truncated zero-tool responses;
  - requests per game;
  - tokens per request;
  - first action latency;
  - actions and completed levels.
- Primary score metric remains paired mean official score.
- Hard gates:
  - no existing win becomes a non-win;
  - completed levels do not decrease;
  - zero-tool deletion failures do not increase;
  - tokens per request do not materially increase through tool-call spam.

## Kill rule

Reject if tool-call spam slows action throughput, loses an existing win,
reduces completion, or leaves the zero-tool truncation rate unchanged without
any compensating action-efficiency gain.

## Status

Static and runtime prompt checks pass. No kernel push, remote dev, or scoring
submission exists.
