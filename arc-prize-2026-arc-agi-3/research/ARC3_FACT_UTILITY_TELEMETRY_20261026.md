# ARC3 Per-Fact Utility Telemetry

Recorded: `2026-10-26T11:30:00Z`

## Problem

The previous evidence-loop metrics recorded retrieval turns in aggregate, but
not whether specific playbook facts (`PBxxxx`) were followed by useful or
unhelpful outcomes. That made it impossible to distinguish:

- a durable fact that repeatedly supported productive actions;
- a plausible fact followed by no-op/HUD-only behavior;
- a fact cited only once;
- an unused fact that occupied prompt space.

## Enhancement

Revision 12 adds per-fact observed-effect telemetry without changing fact
ranking or action selection.

For each cited fact ID, metrics record:

- `citations`;
- `action_turns`;
- `transition_turns`;
- `gameplay_change_turns`;
- `level_completion_turns`;
- `noop_or_hud_turns`;
- `last_cited_at`.

The table is bounded to the 64 most recently cited facts. Larger histories are
pruned by `last_cited_at`; full event evidence remains in the append-only store.

## Stage-0 integration

Every per-game evidence metrics file must contain a `fact_usage` object.
Stage-0 reports:

- fact-usage entry count;
- total fact citations.

An empty table is valid when no model turn cited a fact; it is not treated as a
failure.

## Validation

- a turn citing `PB0001` with one gameplay-changing transition increments all
  relevant counters exactly once;
- a non-completing transition leaves the level-completion counter at zero;
- Stage-0 accepts an empty or populated fact-usage object;
- missing fact-usage schema fails the evidence-adoption gate;
- base and Kaggle Python suites pass `503/503`.

## Future use

This telemetry can support a later adaptive retention model, but no fact is
currently promoted, demoted, or blocked from these counts. A future scorer
must use smoothing and minimum-support gates before changing behavior.

## Artifacts

Treatment:

- bytes: `652650`;
- SHA-256:
  `853a11ade2c2d94d79a95b1f078298e044e7e55cf8f7b8e210fc2462535c542d`.

Control:

- bytes: `652166`;
- SHA-256:
  `50c8af874523b6f757726f1327f81919b2c98e78b7c30d33c93eec8abf15f90a`.

No-op guard candidate:

- bytes: `652428`;
- SHA-256:
  `8483b0cc20a2f03943b64d922a1970126aa7208ca56878afda721862f2d87693`.

## Claim boundary

This is observation-only telemetry with local tests. It has no remote adoption,
RHAE gain, or hidden-score evidence.
