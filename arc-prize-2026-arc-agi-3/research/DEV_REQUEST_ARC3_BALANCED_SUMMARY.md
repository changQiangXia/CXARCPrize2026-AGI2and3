# ARC3 balanced vs bounded summary interval dev request

Approval phrase:

`批准 ARC3 pure-summary-balanced vs bounded matched dev，不提交`

## Arms

- control:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current-bounded`
  version 1 (`SUMMARY_INTERVAL_TOKENS=8192`);
- treatment:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current-balanced`
  version 1 (`SUMMARY_INTERVAL_TOKENS=12288`).

One non-competition pass over the exact ten-game panel, ten active streams, and
a 45-minute per-game limit.

## Why

Both arms use startup-hardened memory-v3 with adaptive code removed and the
same `4096` summary output cap.

The recorded-trace proxy estimates:

- 234 triggers at 8k across ten games;
- 168 at 12k;
- busiest game 30 -> 21.

This tests whether lower summary-call overhead improves hidden-like long-run
transfer without losing too much retained state.

## Required receipts

- summary call counts by game;
- summary latency and truncation;
- actions/wall-clock per completed level;
- post-summary starvation;
- score, levels, and full wins;
- no lost incumbent win;
- no systemic failure.

## Decision

No scoring submission is authorized.
