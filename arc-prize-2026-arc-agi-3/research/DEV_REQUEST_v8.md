# ARC-AGI-3 v8 Scheduler Dev Request

Recorded:

- UTC: `2026-10-21T20:07:53Z`
- UTC+8: `2026-10-22T04:07:53+08:00`

Status: prepared, awaiting explicit user approval. No push or run has occurred.

## Purpose

This is the minimum run that can answer a question the local E3 simulator
cannot: with the real Qwen3.8/SGLang/RTX PRO 6000 stack, do all 15 sessions
start, reach real context trims, hand over the 10 active slots according to the
D-prime gate, and finish the complete artifact set under the clean guard
configuration?

It is not a score-comparison experiment and must not create or submit a
competition prediction.

## Frozen candidate

- Kernel: `intoxicatinglips/arc3-duck-d-prime-candidate`
- Notebook SHA-256:
  `1f76d715d2ed4724d79cece683425b384352dca3e0cf317a1c3dc4fc6de48abe`
- Metadata SHA-256:
  `a92a15a850a80a042901f5b7fb3eb5a0db3cf4bde6b73e9da0a670446866a093`
- Readiness:
  `research/ARC3_CANDIDATE_READINESS.json`

## Configuration

- Private kernel, offline, RTX PRO 6000.
- 15 public dev games from the frozen v7 panel.
- Outer session concurrency: `len(DEV_GAMES)` = 15.
- Internal active-stream gate: 10.
- Per-game runtime: 1200 seconds.
- One pass.
- `ARC3_STAGNATION_BATCH_LIMIT=0`.
- `ARC3_STAGNATION_REGROUND=0`.
- `ARC3_STAGNATION_PRIORITY_DECAY=0`.
- `ARC3_DIAG_CONCURRENCY` enabled only for non-submission dev.
- No competition submission and no polling loop.

## Local basis

- The candidate's embedded harness patch chain applies after the newline that
  Jupyter `%%writefile` adds.
- The local scheduler formula is value-for-value matched against the notebook's
  embedded `d_parts/d_value`.
- Measured v7 context growth predicts first trims between roughly 548 and 997
  active seconds.
- E3 simulation at 1200 seconds starts all 15 games and observes real
  trim-triggered handover candidates.
- E3 gives no evidence of a score gain: D-prime `12.64` versus FIFO `12.69` on
  the current-level completion proxy.

## Pass criteria

1. Kernel reaches COMPLETE and writes all 15 benchmark game runs.
2. Every game has a non-null first action.
3. Request logs show context trim for at least one game.
4. Gate diagnostics report at least one handover.
5. Clean guard flags and 15/10/1200 configuration are confirmed.
6. Benchmark, events, request logs, diagnostics, and status artifacts exist.
7. No competition submission is created.

## Failure handling

- If the kernel fails for infrastructure/runtime reasons, inspect the downloaded
  log once and fix locally.
- If the run completes but no trim or no handover is observed, reject this dev
  design and return to the simulator; do not spend another run to break the tie.
- If trim and handover occur, freeze the evidence and use it only for
  integration/calibration. A score claim still requires a separate, approved
  replicated comparison.

## Exact approval phrase

`批准 ARC3 dev，不提交`
