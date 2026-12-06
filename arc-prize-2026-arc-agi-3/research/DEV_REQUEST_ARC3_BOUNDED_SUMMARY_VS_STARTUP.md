# ARC3 memory-v3 startup vs bounded pure-summary dev request

Recommended post-zero direct validation.

Approval phrase:

`批准 ARC3 memory-v3-startup vs pure-summary-bounded matched dev，不提交`

## Arms

- control:
  `intoxicatinglips/arc3-memory-v3-startup-hardened` version 1;
- treatment:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current-bounded` version 1.

One non-competition pass over the exact ten-game panel, ten active streams, and
a 45-minute per-game limit.

## Why

Adaptive-floor v1 scored `0.00` online. H68 restores the original memory-v3
policy and startup-hardened path, removes every adaptive module/cell, and keeps
only the bounded summary/current stack.

The 4,096-token summary cap retains a 10x margin over the 384-token maximum
observed in the local surrogate while reducing the 12,288-token worst case.

## Required receipts

- both arms complete all ten games;
- no adaptive module or controller activation;
- summary accepted/rejected and truncated counts;
- summary latency and post-summary action starvation;
- per-game score, levels, actions, and wall-clock;
- all incumbent wins preserved;
- no systemic startup/scorecard failure.

## Decision

No scoring submission is authorized.

## Prepared launcher

Dry-run:

`python -m src.push_arc3_matched_dev --mode summary-rescue`

Plan:

`research/experiments/plans/arc3_startup_vs_pure_summary_bounded_dev_1p.json`

The launcher fails closed until both kernel-push and remote-dev authorization
flags are explicitly enabled. It never submits scoring.
