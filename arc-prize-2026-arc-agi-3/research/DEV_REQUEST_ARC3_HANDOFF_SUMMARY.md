# ARC3 compact-summary vs handoff-summary matched dev request

> Blocked after adaptive-floor v1 (`57746633`) scored `0.00` online. H62 and
> H63 both inherit that base. Use the de-adapted summary/current request.

Approval phrase:

`批准 ARC3 compact-summary vs handoff-summary matched dev，不提交`

## Scope

This is one matched non-competition pair:

- control:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-compact-summary`
  version 1;
- treatment:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-handoff-summary`
  version 1;
- exact ten-game dev panel;
- one pass per arm;
- 45 minutes per game;
- ten active streams;
- no competition submission and no scoring submission.

The treatment differs from the control only in the summary prompt prefix. H62
uses 7-10 compact bullets. H63 uses fixed `CURRENT / VERIFIED / REFUTED /
OPEN / PLAN / BUDGET / LIMITS` labels.

## Why

On 40 checkpoints from the recorded adaptive-floor dev run, H63 improves
game-clustered fact recall by `11.31pp` and field coverage by `32.14pp`, while
using `78.4%` of H62 summary length.

On 25 independent public transcript holdouts, H63 improves fact recall by
`12.27pp` and field coverage by `44.57pp`, with approximately equal length.
Both holdout intervals exclude zero.

This validates the prompt contract only. Full-game behavior still requires the
matched dev run.

## Required receipts

- both arms complete all ten games;
- summary request/acceptance counts;
- summary text and length distribution;
- field and repetition audit;
- action starvation and finish-time telemetry;
- per-game score, completed levels, and full wins;
- no loss of an incumbent full win;
- no traceback, OOM, kernel death, or benchmark failure.

## Decision

Do not submit scoring automatically after this pair. A scoring candidate still
requires separate explicit approval.
