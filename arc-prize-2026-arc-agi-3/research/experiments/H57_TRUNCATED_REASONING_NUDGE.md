# H57: Truncated-Reasoning Retry Nudge

Registered at `2026-10-29 Asia/Shanghai`.

## Defect

The adaptive-floor v1 run had five `finish_reason=length` responses with no
tool call. Each consumed exactly 12,288 completion tokens. The control had
seven `length` responses and two normal-`stop` responses with no tool action.

Two of the adaptive failures occurred at separate points in `re86`. The
generic “You have not acted yet” retry recovered each time, but the full
truncated reasoning remained in context: two immediate retry prompts grew by
`12,927` and `12,959` tokens respectively.

The frozen harness already has a better retry prompt:

> Your previous reply was CUT OFF before the tool call finished... Keep your
> reasoning much shorter this time and emit the `python` tool call early enough
> that it completes within the output limit.

That branch is currently selected only after malformed truncated tool calls.
Pure reasoning-only truncation leaves `truncated_tool_call=False` and receives
the generic nudge.

## Candidate

- Directory: `kaggle_kernels/arc3_adaptive_floor_length_nudge/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-length-nudge`
- Notebook SHA-256:
  `c66660ef590e14c1c7169b649fda511b1fd2fd4f45e4b53e636de2b39965706a`
- Control: adaptive-floor v1
- Single source change:

```python
# before
truncated_tool_call = False

# after
truncated_tool_call = (
    str(result.finish_reason or "").strip() == "length"
)
```

The source patch is applied after the frozen harness patch and fails closed if
its unique anchor is absent. No model, sampling, scheduler, vision, memory, or
game score policy changes.

## Pre-registered evaluation

- Exact ten-game matched control.
- Primary process metric: length-truncated no-tool responses and total
  completion tokens lost to output caps.
- Primary outcome metric: paired mean official score.
- Hard gates:
  - no existing win becomes a non-win;
  - completed levels do not decrease;
  - total completion tokens spent on short-reasoning retries decrease;
  - no increase in malformed tool calls or no-tool finalizer failures.

## Kill rule

Reject if the fix does not reduce repeated output-limit burns, loses a win,
reduces completion, or introduces malformed/duplicate tool calls.

## Status

Static validator and actual embedded-patch execution test pass. No kernel push,
remote dev, or scoring submission exists.
