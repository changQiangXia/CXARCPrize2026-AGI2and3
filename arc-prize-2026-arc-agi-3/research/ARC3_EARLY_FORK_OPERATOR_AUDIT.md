# ARC-AGI-3 Early Goal-Fork Operator Audit

Created: `2026-10-25T09:19:01.952571+00:00`

This audit selects the early-fork timing and exposure cap. It does not establish a hidden score gain.

## Successful-route ranking at early offsets

| Offset | Checkpoints | Current rank-1 | Fork rank-1 | Delta |
|---:|---:|---:|---:|---:|
| 4 | 172 | 0.250 | 0.320 | +0.070 |
| 8 | 153 | 0.209 | 0.379 | +0.170 |

Game-cluster bootstrap on the rank-1 delta:

| Offset | Games | Mean delta | 95% CI | W/T/L |
|---:|---:|---:|---:|---:|
| 4 | 24 | +0.066 | [+0.015, +0.116] | 10/12/2 |
| 8 | 24 | +0.161 | [+0.072, +0.256] | 11/12/1 |

Level-1-only checkpoints, matching the candidate scope:

| Offset | Games | Current rank-1 | Fork rank-1 | Mean delta | 95% CI | W/T/L |
|---:|---:|---:|---:|---:|---:|---:|
| 4 | 20 | 0.350 | 0.400 | +0.050 | [+0.000, +0.150] | 1/19/0 |
| 8 | 15 | 0.067 | 0.400 | +0.333 | [+0.133, +0.600] | 5/10/0 |

Paired checkpoint significance:

| Offset | Selected only | Current only | Both | Neither | McNemar exact p | Game sign-test p |
|---:|---:|---:|---:|---:|---:|---:|
| 4 | 1 | 0 | 7 | 12 | 1.0000 | 1.0000 |
| 8 | 5 | 0 | 1 | 9 | 0.0625 | 0.0625 |

## Level-1 trigger frequency

| Actions before fork | Tufa runs | Triggers/run | L1 completed | L1 failed | Failed share |
|---:|---:|---:|---:|---:|---:|
| 4 | 500 | 1.000 | 252 | 248 | 0.496 |
| 6 | 500 | 0.984 | 244 | 248 | 0.504 |
| 8 | 500 | 0.972 | 238 | 248 | 0.510 |

## Contradiction retry opportunity

- Audited pass-0 runs: `24`
- Action at offset 8 was no-op/HUD-only: `5` (0.208)
- Retryable failed level 1: `4`
- Retryable completed level 1: `1`

A retry is armed at most once and remains inside the existing two-probe-per-level cap.

## Native-engine early checkpoint

- Skyfall games at offset 8: `11`
- Rank-1 canonical hits: `9` / `16` (0.562)

## Pass-0 completion association

This joins canonical-route rank-1 hits to the separate Tufa pass-0 outcome. It is an ecological association, not a fork intervention.

- Matched games: `15`
- Rank-1 hit games completing level 1: `2` / `6` (0.333)
- Rank-1 miss games completing level 1: `4` / `9` (0.444)
- Completion risk difference: `-0.111`; bootstrap interval `[-0.556, +0.389]`
- Fisher exact two-sided p: `1.0000`
- Pass-0 score delta for route hit: `+0.578`; bootstrap interval `[-1.062, +3.032]`

## Decision

Use offset 8 as the single initial level-1 fork. On level-1-only checkpoints it has the strongest observed route-ranking signal, a positive game-cluster bootstrap lower bound, and no per-game rank-1 regression across the audited games. However, the gain comes from only 15 level-1 checkpoints: five selected-only and zero current-only pairs give an exact McNemar p of 0.0625. The separate pass-0 completion association is not positive, so the route-ranking signal does not establish extra level completion. Keep the branch as a dev hypothesis, not a promoted mechanism. It adds at most two early calls per game, one initial fork and one contradiction retry.
