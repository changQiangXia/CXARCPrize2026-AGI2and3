# ARC2 cross-pool top-3 agreement audit

Recorded:

- UTC: `2026-11-01T06:58:00Z`
- UTC+8: `2026-11-01T14:58:00+08:00`

Status: `reject_cross_pool_top3_without_gate`

## Motivation

The current D4 adapter generated the exact `3e980e27_0` grid at adapter rank
3, while the frozen base pool also had the same grid at rank 3. This suggested
a cross-pool rank-agreement rescue beyond the current rank-2 anchor.

## Rule tested

For each output, require the same exact candidate to appear in both base A+B
and adapter C top-3 lists. The first such candidate may replace `attempt_2`;
`attempt_1` remains frozen. Both the unrestricted rule and an adapter-top1
anchor variant were tested.

## Results

The rule is not safe:

| Panel | Delta | Gains | Losses |
| --- | ---: | --- | --- |
| public / seed0 proxy | `-2.000` | 2 | 5 |
| public / seed1 proxy | `0.000` | 0 | 0 |
| pilot8 | `-1.500` (unanchored) | 0 | 2 |
| eval16 | `+1.000` | `dfadab01_0` | 0 |
| D4 partial 19 | `+1.000` | `3e980e27_0` | 0 |

The apparent heldout gain is real for that fixed task, but the public/source
proxy losses show that rank-3 cross-pool agreement is not a general precision
signal. It is not integrated into the finalist.

No Kaggle API action, kernel push, dev run, dataset upload, or scoring
submission was performed.
