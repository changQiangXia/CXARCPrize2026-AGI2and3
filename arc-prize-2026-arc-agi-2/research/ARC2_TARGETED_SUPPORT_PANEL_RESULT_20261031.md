# ARC2 targeted support panel result

Recorded:

- UTC: `2026-10-31T10:56:36Z`
- UTC+8: `2026-10-31T18:56:36+08:00`
- Decision: `kill_transformed_support_mechanisms`

## Panel

- 4 transformed public evaluation tasks;
- 6 outputs;
- two serial NVARC seeds;
- seed X completed all four A and four B-tail tasks;
- seed Y completed all four A and four B-tail tasks;
- no Kaggle request, kernel push, dataset upload, dev, or submission.

## Seed results

Seed X had exact-oracle coverage on 5 of 6 outputs and solved all 5 with its
top-two selection. It therefore had no recoverable output under its own
control.

Seed Y had exact-oracle coverage on 4 of 6 outputs and solved all 4 with its
top-two selection. Relative to its own control, `tx4707ff7a5d_0` was a new
solve.

That seed-Y gain is not a panel gain:

- the registered panel control is seed X;
- seed X already solved `tx4707ff7a5d_0`;
- changing the baseline to seed Y would manufacture a gain that the completed
  intended comparison did not contain.

## Deployable overlay

The A+B deployable overlay uses Pass A and Pass B candidates from both seed
runs for simple majority and three-of-four supermajority.

| Arm | Score | Delta | Gained | Lost |
|---|---:|---:|---:|---:|
| seed-X control | 75.0 | 0.0 | 0 | 0 |
| simple majority | 75.0 | 0.0 | 0 | 0 |
| 3/4 supermajority | 75.0 | 0.0 | 0 | 0 |

There was one true recoverable output under the seed-X control:

`tx1dd56dfa9f_0` (the transformed `80a900e0_0`).

Its exact truth was Pass B rank-1 in seed Y, while seed X had no exact
candidate. For seed Y:

- incumbent `attempt_2` was wrong by 7 pixels;
- the 3/4 replacement fixed 6 pixels;
- the final replacement remained wrong by 1 pixel;
- exact-output score therefore did not improve.

## Decision

- kill the current fixed top-two pixel-supermajority mechanism;
- do not run the larger screen-confirm panel for this killed rule;
- do not use the seed-Y-only new solve as net evidence;
- do not create a candidate and do not request dev.

The next selector must address the observed one-pixel miss and the lower-rank
B winner, for example by choosing an exact source candidate when its
cross-pass evidence is stronger than pixel synthesis. That is a different
mechanism and requires its own held-out confirmation.

## Evidence

- `research/ARC2_TARGETED_SUPPORT_PANEL_20261031.json`
- `research/ARC2_TARGETED_DEPLOYABLE_OVERLAY_20261031.json`
- `research/targeted_support_panel/run_x/run.log`
- `research/targeted_support_panel/run_y/run.log`
