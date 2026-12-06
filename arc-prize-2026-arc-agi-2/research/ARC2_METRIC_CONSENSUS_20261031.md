# ARC2 metric-consensus selector

Recorded: `2026-10-31T15:12:00Z`

Status: `held_component_needs_independent_task_panel`

## Rule

For every output:

1. rank exact unique candidates separately by KGMon and augmentation-NLL in
   each independent pass;
2. take the top two from each of the four rankings;
3. rank candidates by appearance count, then Borda score, then best KGMon
   rank;
4. require the selected candidate to match the incumbent `attempt_2` shape;
5. keep `attempt_1` fixed and use the highest-ranked non-duplicate candidate
   for `attempt_2`.

This is a zero-parameter consensus rule. It does not use task IDs or
ground-truth features at inference.

## Public evaluation replay

Against the same A/B candidate pool:

| Metric | Control | Consensus |
|---|---:|---:|
| Score | 27.361 | **29.444** |
| Delta | - | **+2.083** |
| Gained outputs | - | 3 |
| Lost outputs | - | 0 |
| Changed attempt 2 | - | 45 |
| Correct changes | - | 3/45 |

Gains:

- `4c7dc4dd_0`;
- `800d221b_0`;
- `b5ca7ac4_0`.

Task bootstrap is `[0, +5.0]`. The gain is real on the fixed public panel but
the selector changes many outputs and its lower confidence bound is zero.

## Independent replay

On the targeted two-seed panel, control `75.0` becomes `100.0`, gaining
`tx1dd56dfa9f_0` with zero losses.

On the transformed panel:

| Seed | Control | Consensus | Gains | Losses |
|---|---:|---:|---|---|
| 1 | 25.0 | 50.0 | `tx17fafab979_0` | none |
| 2 | 25.0 | 25.0 | none | none |
| 3 | 0.0 | 0.0 | none | none |

The rule is non-regressive across all observed seed panels, but it is not
uniformly positive and shares some source families with the public gains.

## Stricter churn controller

Requiring a candidate to appear in at least three of the four top-two
rankings retains only the public `800d221b_0` gain (`+0.833`) with six
changed outputs. It has no gain on the independent targeted/stress panels,
so the stricter version is too small for promotion.

## Decision

Keep the zero-parameter metric consensus as a research component. Do not
integrate it as the finalist yet and do not request dev:

- the public gain is only `+2.083`;
- 45 attempt-2 changes create material hidden risk;
- the independent panels are non-regressive but do not show a uniformly
  replicated gain.

The next acceptable use is as a component in a larger candidate only if a
separate candidate-generation improvement and a stronger churn controller
both survive additional task-disjoint evaluation.

## Evidence

- machine report:
  `research/ARC2_METRIC_CONSENSUS_20261031.json`;
- implementation:
  `src/arc2_metric_consensus_selector.py`;
- audit:
  `src/audit_arc2_metric_consensus.py`;
- tests:
  `tests/test_arc2_metric_consensus_selector.py`.
