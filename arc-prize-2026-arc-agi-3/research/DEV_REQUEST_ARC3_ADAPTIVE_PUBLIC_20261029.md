# ARC3 Adaptive Context Matched Dev Request

Recorded:

- UTC: `2026-10-28T16:27:13Z`
- UTC+8: `2026-10-29T00:27:13+08:00`
- Status: ready for approval; not pushed and not run

## Requested Pair

1. Control:
   `intoxicatinglips/arc3-memory-adaptive-v3-control`
2. Treatment:
   `intoxicatinglips/arc3-memory-adaptive-floor`

Optional third arm after the first pair is healthy:

3. `intoxicatinglips/arc3-memory-adaptive-public`

## Why This Pair

The two notebooks have identical runtime cells. The only source difference is
the default profile:

- control: `v3`, exact memory-v3 behavior;
- treatment: `adaptive_floor`, memory-v3 plus adaptive context/image budgets;
- optional public arm: `adaptive`, which additionally enables evidence-gated
  public mechanisms.

This makes the first dev comparison a true one-variable test.

## Hard Gates

Reject the run if any condition occurs:

- worker does not assert the expected RTX PRO 6000;
- server health does not reach `ready`;
- warmup-only or zero-model-token execution;
- fewer than ten game records;
- no real actions from any game;
- adaptive controller inactive on the adaptive-floor arm;
- budget outside `65,536..118,272`;
- image scale outside `4..10`;
- missing adaptive telemetry;
- traceback, CUDA error, OOM, mount failure, or scorecard crash;
- unexpected circuit-breaker fallback.

## Non-Gates

The following do not promote or kill a candidate by themselves:

- ten-game dev RHAE;
- one game's action efficiency;
- generated-token total without completed levels;
- image-token share without preservation of completed levels.

## Claim Boundary

This is a private, non-scoring dev request. It does not authorize a competition
submission. The adaptive profile has no confirmed delta over `30.23`.
