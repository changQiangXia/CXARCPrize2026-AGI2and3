# ARC2 secondary dual-metric runner-up hedge

Recorded:

- UTC: `2026-11-02T13:39:47Z`
- UTC+8: `2026-11-02T21:39:47+08:00`

Status: `shadow_only_after_no_actual_evgen_trigger`

## Mechanism

When the two independent TFS passes disagree on KGMon top 1, the structural
selector uses a pooled hedge. The retained addition is narrower:

1. take pass-B rank 2 under KGMon;
2. require the same grid to be top 2 under pass-B augmentation-NLL;
3. require at least three pass-B view votes;
4. require the candidate to differ from both selected attempts;
5. never change attempt 1.

This is label-free and uses only candidate generation and score fields. It does
not compare raw likelihood scales across passes or use task IDs.

## Frozen-pool panel

| Arm | Public units | Public percentage | Changed outputs | Gains | Losses |
| --- | ---: | ---: | ---: | --- | --- |
| structural selector | `34.8333` | `29.0278` | n/a | n/a | n/a |
| conservative guard | `36.3333` | `30.2778` | `22` | `3dc255db_0` | none |
| + secondary hedge | **`39.8333` final composite** | **`33.1944`** | **`25` guard changes** | **`4c7dc4dd_0` added** | **none** |

The hedge itself introduces only three changed outputs on the 120-task public
panel and one exact gain. It fires zero times on the local TTT, transformed,
rank-fusion, and targeted panels and introduces no loss on any replayed panel.

Because the earlier conservative guard and semantic/Astra/sparse layers are
unchanged, the final composite moves from `39.3333` to `39.8333`.

## Rejected rank-3 families

High-support rank-3 selectors were also tested against the same structural
base and rejected:

- base rank 3 + pass-B rank 3 + at least three votes:
  `+0.8333` public units but lost `d8e07eb2_0`;
- base rank 3 + combined support at least five:
  `+0.8333` but lost `2d0172a1_1`;
- broader both-pass top-4 families lost `a6f40cea_0` or `2d0172a1_1`.

The gains were largely already covered by `b5ca7ac4_0` from the semantic
expert. These families are not retained.

## Claim boundary

This is a public/independent candidate-pool result, not a hidden-score
estimate. The local Evgen cross-expert A/B panel is running separately to test
whether the actual model schedule materializes the relevant candidates.

Final actual-transfer update at `2026-11-02T22:03:00+08:00`: the hedge did not
trigger on `4c7dc4dd`; the truth remained absent from the Evgen A/B pool. It is
removed from the safe primary candidate and retained only as a zero-loss shadow
mechanism.

## Evidence

- implementation: `src/arc2_pixel_guard.py`;
- unit tests: `tests/test_arc2_pixel_guard.py`;
- eight-panel audit:
  `research/ARC2_STRUCTURAL_CROSS_EXPERTS_20261102.json`;
- candidate:
  `kaggle_kernels/candidate_arc2_evgen_structural_cross_experts/`.
