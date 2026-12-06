# ARC3 Mixed-Modality Operator Stack Rejection

Recorded:

- UTC: `2026-10-24T20:31:00Z`
- UTC+8: `2026-10-25T04:31:00+08:00`

## Decision

Reject the mixed control/click operator stack as the main candidate. Do not
promote `candidate_duck_memory_operator_stack` or
`candidate_duck_memory_scheduler_stack` without removing or reworking the v2
mixed-modality branch.

The earlier broad comparison suggested a large gain because it compared v2
candidate exposure against an older unconstrained ranking strategy. That was
not a matched arbitration comparison.

## Strict matched result

The strict audit restored the same 539 successful-route checkpoints and ran the
actual candidate probes for both v1 and v2 arbitration on the native engine:

- v1 any-state hits: `293/539`
- v2 any-state hits: `302/539`
- any-state delta: `+9` (`+1.67` points)
- any-state game-bootstrap 95% lower bound: `-0.22` points
- v1 rank-1 hits: `243/539`
- v2 rank-1 hits: `247/539`
- rank-1 delta: `+4` (`+0.74` points)
- rank-1 game-bootstrap 95% lower bound: `-0.93` points
- execution errors: `0`

The point estimates are positive, but neither confidence interval establishes
a robust gain. A `+9` hit increase is too small to justify the extra prompt
branch and modality-selection risk.

## Failure diagnosis

The v2 branch increased click exposure from `100` to `398` checkpoints, but:

- most extra exposures used weakest fallbacks (`nearest gameplay change` or
  `persist last click coordinate`);
- the candidate list frequently included a click that was plausible but not
  the canonical next action;
- v1 and v2 had the same click-first rate (`131/539`), so the gain came only
  from adding a secondary click, not from a better primary decision;
- a second click added at most three unique canonical hits and increased
  selection ambiguity;
- native Skyfall canonical advancement remained `48`, with rank-1 remaining
  `45`, so no OOD improvement disproved the failed secondary branch.

## Preserved work

The following evidence remains valid:

- the old repeat/unique click rule improves click-only windows;
- the early level-1 fork improves early route rank-1 selection for the states
  where it fires;
- the 2-control cap remains safer than exposing all controls;
- the v2 code and audits are retained as negative evidence and can be used for
  a future selector, but not as the default policy.

## Next direction

Return to `candidate_duck_memory_early_fork` as the uncontaminated operator
branch. Test scheduler coverage separately. Do not combine scheduler changes
with v2 mixed modality.

Artifacts:

- `research/ARC3_MIXED_ROUTE_STRICT_AUDIT.json`
- `research/ARC3_MIXED_ROUTE_STRICT_AUDIT.md`
- `research/ARC3_MIXED_ROUTE_MODALITY_AUDIT.json`
- `research/SKYFALL_OPERATOR_COUNTERFACTUAL_V2.json`
