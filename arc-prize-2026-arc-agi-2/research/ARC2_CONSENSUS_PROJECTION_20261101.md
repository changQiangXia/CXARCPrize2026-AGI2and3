# ARC2 consensus projection

Recorded: `2026-11-01T05:40:00+08:00`

Status: `held_no_independent_gain`

## Rule

Compute the frozen three-of-four A/B top-two pixel consensus, then submit the
nearest exact candidate from the union of A/B top-four candidates instead of
the synthesized consensus grid. `attempt_1` stays fixed and known Astra
promotions are protected.

## Public replay

| Metric | Value |
|---|---:|
| Control | 27.778 |
| Projection | 30.278 |
| Delta | **+2.500** |
| Bootstrap 95% CI | `[+0.417, +5.417]` |
| Changed outputs | 49 |
| Gained | 4 |
| Lost | 0 |

Gains:

- `78332cb0_0`
- `7ed72f31_0`
- `800d221b_0`
- `b5ca7ac4_0`

The new gain relative to the prior no-synthesis supermajority rule is
`78332cb0_0`. The improvement is distributed over three public task folds.

## Independent panels

Targeted seed X, targeted seed Y, and all three transformed stress seeds had:

- zero output losses;
- no additional exact output.

The panels did not produce a recovered opportunity under the deployed control,
so this result is inconclusive rather than causal evidence in either direction.

## Decision

Do not build or push a candidate from this selector alone. Keep it only as a
possible component after a held-out panel contains an actual recoverable
oracle, or after a new generator creates candidates that make the projection
observable.

Artifacts:

- `src/arc2_consensus_projection_selector.py`
- `src/audit_arc2_consensus_projection.py`
- `research/ARC2_CONSENSUS_PROJECTION_20261101.json`
- `research/experiments/plans/arc2_consensus_projection.json`

