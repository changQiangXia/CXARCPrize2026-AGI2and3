# ARC2 D4 orientation rescue

Recorded:

- UTC: `2026-11-01T06:34:00Z`
- UTC+8: `2026-11-01T14:34:00+08:00`

Status: `held_public_single_gain_independent_panels_no_trigger`

## Rule

Take the rank-1 candidate from the frozen A+B pool and generate its eight D4
variants. Compute each variant's mean pixel agreement with the top-eight raw
candidates of the same shape. Compare the best variant with the current
`attempt_2`; replace `attempt_2` only when its centroid agreement is at least
`0.05` higher. `attempt_1` remains byte-frozen.

The rule uses no task IDs, no evaluation labels, and no model inference.

## Public replay

On all `172` public-evaluation outputs:

| Policy | Delta | Changed | Gains | Losses |
| --- | ---: | ---: | --- | --- |
| margin 0.00 | `+1.500` | 8 | `7ed72f31_0`, `fc7cae8d_0` | none |
| margin 0.02 | `+1.000` | 3 | `fc7cae8d_0` | none |
| margin 0.05 | `+1.000` | 1 | `fc7cae8d_0` | none |
| margin 0.10 | `+1.000` | 1 | `fc7cae8d_0` | none |
| margin 0.15+ | `0.000` | 0 | none | none |

The single public gain is a true new rotation/orientation candidate: the
rank-1 grid's `Trot270` variant is exact, while the raw pool lacks that grid.
The lower gross gain is safer and has much less churn.

## Independent checks

- targeted support seed X/Y: no changes, no gains, no losses;
- transformed pixel stress seed1/seed2: no changes, no gains, no losses;
- adapter-tail public16: no changes, no gains, no losses;
- D4 confirmation control 24: no changes, no gains, no losses.

These panels are non-regressive but do not provide an independent positive
replication. The rule is therefore held as a shadow component, not merged
into the finalist and not used to justify a dev submission.

## Artifacts

- implementation is currently a local replay; no candidate builder was
  changed;
- plan:
  `research/experiments/plans/arc2_d4_orientation_rescue.json`.

No Kaggle API action, kernel push, dev run, dataset upload, or scoring
submission was performed.
