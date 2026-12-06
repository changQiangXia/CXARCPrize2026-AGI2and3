# H58: Dead-Reasoning Context Stub

Registered at `2026-10-29 Asia/Shanghai`.

## Defect

The adaptive-floor v1 run produced five `finish_reason=length` responses with
no tool call. Each burned the full 12,288-token completion cap, for 61,440
tokens total.

Across the matched control and adaptive run, the request-log audit found 14
no-action responses in 1,720 responses: 12 `length` and 2 normal `stop`.
Every one recovered on the next response, but the median immediate
prompt-token growth after a no-action reply was 12,943 and the maximum was
13,363.

The length-nudge H57 fix classifies those responses for the existing
shorter-reasoning retry prompt, but it does not remove the dead reasoning from
context. In both observed `re86` recoveries, the next request grew by 12,927
and 12,959 prompt tokens. The model therefore pays to carry a failed thought
into the retry and later history.

Public discussion `743319` independently reports the failure mode:

- one truncated no-action turn can be followed by repeated no-action turns;
- repeating the same generic prompt gives the model no new recovery signal;
- the failed reply remains in recent history and biases further imitation.

The frozen harness already contains `ARC3_STUB_DEAD_REASONING`, default off.
When enabled, a reasoning-only response with no content or tool call is
replaced in context by a short stub while the full text remains in the
transcript.

## Candidate

- Directory: `kaggle_kernels/arc3_adaptive_floor_dead_reasoning/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-dead-reasoning`
- Notebook SHA-256:
  `e07a151ab2138daf804983db82ae61e3d82e1f66bd0f01445a99b77a3162c80e`
- Control: H57 length-nudge
- Additive treatment: `ARC3_STUB_DEAD_REASONING=1`
- H57's `finish_reason=length` classifier remains byte-exact
- No model, scheduler, vision, guard, or gameplay-policy change

## Why this is a single treatment

H57 supplies the explicit “previous reply was cut off, think less, act sooner”
retry signal. H58 adds the missing context hygiene: the failed reasoning is not
eligible for replay. The two parts form one recovery mechanism for the same
no-action output-limit failure.

The matched experiment is H57 versus H58. That isolates the stub switch without
confounding it with adaptive-floor v1.

## Pre-registered evaluation

- Exact ten-game matched panel.
- Primary process metrics:
  - prompt-token growth after output-limit no-tool responses;
  - repeated length failures after an initial truncation;
  - malformed and missing tool-call rates;
  - actions and completed levels.
- Primary outcome metric: paired mean official per-game score.
- Hard gates:
  - no existing win becomes a non-win;
  - completed levels do not decrease;
  - dead reasoning is absent from retry requests;
  - malformed tool calls and no-tool finalizer failures do not increase.

## Kill rule

Reject if the dead reasoning is still replayed, tool-call correctness or
completed levels regress, an existing win disappears, or the stub causes a
new no-action loop.

## Status

Deterministic builder, fail-closed package validator, embedded harness-switch
check, and runtime flag check pass. The candidate is 666,707 bytes. No kernel
push, remote dev, or competition submission exists.
