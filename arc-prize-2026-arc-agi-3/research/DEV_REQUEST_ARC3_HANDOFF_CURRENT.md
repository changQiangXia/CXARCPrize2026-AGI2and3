# ARC3 handoff-summary vs deterministic-current matched dev request

> Blocked after adaptive-floor v1 (`57746633`) scored `0.00` online. H63 and
> H64 both inherit that base. Do not execute this pair until re-based on the
> de-adapted H65 package.

Approval phrase:

`批准 ARC3 handoff-summary vs deterministic-current matched dev，不提交`

## Scope

Run one matched non-competition pair over the exact ten-game dev panel:

- control:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-handoff-summary`
  version 1;
- treatment:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-handoff-current`
  version 1;
- one pass per arm, ten active streams, 45 minutes per game;
- no competition submission and no scoring submission.

## Treatment

H64 keeps the H63 model request and seven-field summary prompt unchanged. After
the summary is generated, it repairs only the CURRENT line with authoritative
harness state: level, end action number, progress status, and latest action.
Model-authored non-status findings remain.

## Local evidence

Deterministic replay over recorded H63 summaries:

- dev fact recall `+1.95pp`, game-cluster interval `[+0.59pp, +3.40pp]`;
- holdout fact recall `+5.33pp`, interval `[+1.00pp, +11.00pp]`;
- summary length grows by only 16-19 characters;
- 900-character pass rate is unchanged.

## Required receipts

- both arms complete all ten games;
- summary CURRENT lines and runtime metadata are paired per attempt;
- stale-summary injections: zero;
- summary length and acceptance telemetry;
- action starvation, actions/wall-clock per completed level;
- per-game score, completed levels, full wins;
- no incumbent win loss;
- no traceback, OOM, kernel death, or benchmark failure.

## Decision

This pair evaluates summary reliability only. Scoring submission remains
disabled and requires separate explicit approval.
