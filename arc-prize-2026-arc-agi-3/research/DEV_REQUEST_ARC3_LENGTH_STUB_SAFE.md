# ARC3 memory-v3 startup vs length-stub-safe dev request

Low-risk process-only validation after adaptive-floor scored `0.00`.

Approval phrase:

`批准 ARC3 memory-v3-startup vs length-stub-safe matched dev，不提交`

## Arms

- control:
  `intoxicatinglips/arc3-memory-v3-startup-hardened` version 1;
- treatment:
  `intoxicatinglips/arc3-memory-v3-length-stub-safe` version 1.

One non-competition pass over the exact ten-game panel, ten active streams, and
a 45-minute per-game limit.

## Why

This preserves the original memory-v3 policy and adds only two process fixes
for observed failures:

- classify every output-limit response for the shorter retry prompt;
- replace dead truncated reasoning with a compact stub.

Summary, CURRENT repair, and adaptive context/image control remain off.

## Required receipts

- both arms complete all ten games;
- retry and dead-stub activation counts;
- zero-tool/length response counts;
- score, levels, wins, actions, and wall-clock;
- no incumbent win loss;
- no systemic startup or worker failure.

## Decision

No scoring submission is authorized.

## Prepared launcher

Dry-run:

`python -m src.push_arc3_matched_dev --mode length-stub-safe`

Plan:

`research/experiments/plans/arc3_startup_vs_length_stub_safe_dev_1p.json`

The launcher fails closed until both kernel-push and remote-dev authorization
flags are enabled. It never submits scoring.
