# ARC2 pixel supermajority audit

Recorded:

- UTC: `2026-10-31T08:50:22Z`
- UTC+8: `2026-10-31T16:50:22+08:00`

## Decision

`held_requires_transformed_panel`.

Requiring at least three of four candidate votes before changing a pixel is
more conservative than simple majority and remains no-loss on both candidate
sources:

- full two-seed candidate pools: `+2.500`, 4 gains, 0 losses;
- adaptive Pass A + Pass B: `+2.083`, 3 gains, 0 losses.

It is not eligible for dev because the transformed independent panel has not
validated it and the deployable A+B bootstrap lower bound is still zero.

## Rule

For each output:

1. keep `attempt_1` fixed;
2. take KGMon top two unique candidates from each independent source;
3. retain only grids matching incumbent `attempt_2` shape;
4. change a pixel only when an alternative color receives at least three
   votes;
5. otherwise retain the incumbent pixel;
6. replace `attempt_2` only when the resulting grid differs.

Known Astra promotions are protected.

## Public results

| Candidate source | Control | Score | Delta | Changed | Gain / loss | Bootstrap |
|---|---:|---:|---:|---:|---:|---:|
| Two full independent seeds | `27.778` | **`30.278`** | **`+2.500`** | 53 | 4 / 0 | `[+0.417, +5.417]` |
| Adaptive A+B | `27.778` | **`29.861`** | **`+2.083`** | 33 | 3 / 0 | `[0.000, +5.000]` |

The full-seed supermajority gains:

- `7ed72f31_0`;
- `800d221b_0`;
- `8e5c0c38_0`;
- `8f3a5a89_0`.

The adaptive A+B supermajority gains:

- `7ed72f31_0`;
- `800d221b_0`;
- `b5ca7ac4_0`.

No changed output had a correct incumbent `attempt_2` in either audit. This is
the main public safety signal, but it remains a retrospective observation.

## Relation to simple majority

Simple majority on full seeds was `+3.333` with 61 changes. The 3/4
supermajority rule gives `+2.500` with 53 changes and a positive bootstrap
lower bound. It trades one public gain for fewer edits and a stricter
mechanism. The adaptive A+B score is unchanged while churn falls from 39 to 33.

## Remaining gate

The targeted transformed panel must contain a recoverable oracle and show:

- no loss against the X A+B control;
- at least one supermajority gain.

If it is inconclusive because no recoverable oracle exists, that is not a kill;
the next panel must be selected from tasks with an actual oracle gap.

## Edit-ratio sensitivity

A post-hoc cap on changed-pixel ratio was also inspected:

- full seeds at ratio `<=0.05` retain the same 4 gains with 37 changes instead
  of 53;
- adaptive A+B needs ratio `<=0.20` to retain all 3 gains, at 31 changes.

There is no common transferable threshold that preserves both gains, so the
edit-ratio cap is not promoted. The simpler 3/4 vote rule remains the frozen
control.

No Kaggle API call, kernel push, dev run, or submission was made.

## Evidence

- `research/ARC2_PIXEL_SUPERMAJORITY_20261031.json`;
- `src/audit_arc2_pixel_supermajority.py`;
- `tests/test_arc2_pixel_consensus.py`;
- `research/experiments/plans/arc2_pixel_consensus.json`;
- `research/targeted_support_panel/manifest.json`.

## Final targeted result

Updated UTC `2026-10-31T10:56:36Z`.

The completed targeted A+B overlay had one true recoverable output under the
seed-X control, `tx1dd56dfa9f_0`. The frozen three-of-four rule changed it but
still missed exact truth by one pixel. Simple majority also failed. Both arms
had zero gain and zero loss, so the decision is `kill`.

The earlier full-seed public result remains diagnostic evidence, not a
promotion. This frozen rule is not eligible for a candidate or dev request.

Artifact:

- `research/ARC2_TARGETED_SUPPORT_PANEL_RESULT_20261031.md`.
