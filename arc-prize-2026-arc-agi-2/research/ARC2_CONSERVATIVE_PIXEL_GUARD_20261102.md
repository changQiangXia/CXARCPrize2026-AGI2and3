# ARC2 conservative pixel guard

Recorded:

- UTC: `2026-11-02T13:32:35Z`
- UTC+8: `2026-11-02T21:32:35+08:00`

Status: `demoted_after_actual_evgen_ab_transfer`

Updated:

- UTC: `2026-11-02T13:37:15Z`
- UTC+8: `2026-11-02T21:37:15+08:00`

Final disposition at `2026-11-02T22:03:00+08:00`: the actual three-task Evgen
A/B run did not reproduce `3dc255db_0`; the truth was absent from both passes
and high-quorum synthesis missed pixels. This guard is excluded from the safe
primary candidate and retained only in the aggressive shadow package.

## Motivation

The first cross-expert candidate preserved every observed gain, but the pixel
guard changed 47 public attempt-2 outputs for one net-new exact output. Most
changes were harmless on the recorded panels, yet the low replacement precision
created unnecessary hidden-test exposure.

## Pre-registered comparison

All variants used the same structural selections and the same A/B candidate
pools:

| Guard | Public changes | Public gain | Stress seed 1 gain | Known panel losses |
| --- | ---: | ---: | --- | ---: |
| three-vote synthesis + high quorum + fallback | `47` | `3dc255db_0` | yes | `0` |
| high quorum only | `10` | `3dc255db_0` | no | `0` |
| three-vote synthesis only | `31` | none | no | `0` |
| no generated fallback | `34` | `3dc255db_0` | no | `0` |
| high quorum + generated pass-A fallback | `22` | `3dc255db_0` | yes | `0` |
| + strict secondary dual-metric hedge | **`25`** | **`3dc255db_0`, `4c7dc4dd_0`** | **yes** | **`0`** |

## Selected policy

1. Compute the three-vote repair but keep it diagnostic only.
2. Commit a synthetic repair only when at least ten candidates from both
   independent top-six pools agree.
3. If neither the high-quorum repair nor the diagnostic three-vote repair
   changes the incumbent, and both passes agree on top 1, use the actual
   generated pass-A runner-up.
4. When top 1 disagrees, use pass-B rank 2 only if it is top 2 under both
   KGMon and augmentation-NLL and receives at least three B-view votes.
5. Otherwise preserve structural attempt 2.
6. Attempt 1 is immutable throughout.

The selected policy contains 10 public high-quorum changes, 12 generated
pass-A runner-up changes, and 3 strict pass-B runner-up changes. It adds one
exact output beyond the earlier conservative policy without any panel loss.

## Why this is the better trade

- Synthetic interpolation now requires near-unanimity across 12 strong
  candidates rather than a three-vote plurality.
- All non-high-quorum changes come from a real generated candidate rather than
  a synthetic grid.
- The stress seed 1 transfer gain is retained.
- The secondary hedge adds `4c7dc4dd_0` with only three extra changes across
  the complete public panel.
- The semantic expert's gains are unchanged on four independent panels.
- Public churn falls by more than half with no measured score loss.

## Sensitivity

The ten-vote threshold was already fixed by the public Woguoat source before
this integration. Replaying neighboring values confirms that the composite is
not relying on a lost neighbor:

- 9, 11, and 12 votes retain the secondary dual-metric gain with no public
  loss, but do not trigger `3dc255db_0`;
- exactly 10 votes triggers `3dc255db_0`;
- 8 votes loses `c7f57c3e_0` and is rejected;
- raising the B-runner-up support gate from 2 to 3 changes no solved output
  while removing eleven unnecessary public changes.

This remains a local candidate-pool result. It does not prove hidden-test
safety or full Evgen four-L4 parity.

## Evidence

- implementation: `src/arc2_pixel_guard.py`;
- unit tests: `tests/test_arc2_pixel_guard.py`;
- eight-panel audit:
  `research/ARC2_STRUCTURAL_CROSS_EXPERTS_20261102.json`;
- candidate:
  `kaggle_kernels/candidate_arc2_evgen_structural_cross_experts/`.
