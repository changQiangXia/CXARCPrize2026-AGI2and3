# ARC2 cross-architecture candidate-pool audit

Recorded:

- UTC: `2026-10-31T08:10:50Z`
- UTC+8: `2026-10-31T16:10:50+08:00`

## Decision

`held_no_dev_request`.

The incumbent Koushik-lineage submission and independent NVARC seed pools are
strongly complementary at the oracle level, but none of the answer-free
selectors clears the pre-registered confirmation gate. The best full-panel
zero-loss rule gains `2.083` points, its task-bootstrap interval touches zero,
and task-disjoint top-k selection reduces the gain to `1.250`. This is not a
sufficiently demonstrated improvement to justify consuming a dev slot.

No Kaggle API request, kernel push, remote dev, dataset upload, or competition
submission was performed.

## Inputs

- incumbent submission: `research/submission_local_astra.json`;
- incumbent candidate features:
  `kaggle_kernels/candidate_nvarc_adaptive/local_work/full_eval_passA/`;
- independent candidate archives:
  `research/vendor/nvarc-harness/runs/s0/cands_seed0.tar` and
  `research/vendor/nvarc-harness/runs/s1/cands_seed1.tar`;
- public evaluation truth: scoring only, never selector input;
- known Astra promotion `0934a4d8_0`: always preserved.

The audit implementation is
`src/audit_arc2_cross_architecture_pool.py`; the pre-registered experiment is
`research/experiments/plans/arc2_cross_architecture_pool.json`.

## Oracle complementarity

| Candidate source | Coverage | Oracle score | Gain over control |
|---|---:|---:|---:|
| Incumbent control | 172 outputs | 27.778 | 0 outputs |
| Seed 0 union | 162 outputs | 38.333 | 19 outputs |
| Seed 1 union | 154 outputs | 34.583 | 11 outputs |
| Both seeds union | 172 outputs | **41.667** | **23 outputs** |

The 23-output oracle gap is large enough to justify selector research, but it
does not establish that an answer-free selector can recover those outputs.

## Selector results

All scores are percentages over 120 tasks. `Changed` means the number of
outputs whose `attempt_2` differs from the control; `attempt_1` is fixed.

| Policy | Score | Delta | Changed | Gain / loss | Bootstrap 95% CI |
|---|---:|---:|---:|---:|---:|
| Control | 27.778 | 0.000 | 0 | 0 / 0 | - |
| Naive seed-0 top-1 | 30.694 | +2.917 | 53 | 5 / 1 | `[0.000, 6.250]` |
| Seed-0 top-1 supported by seed 1 | 29.028 | +1.250 | 20 | 2 / 0 | `[0.000, 3.333]` |
| Seed-1 top-1 supported by seed 0 | 29.028 | +1.250 | 23 | 2 / 0 | `[0.000, 3.333]` |
| Symmetric support | 29.028 | +1.250 | 29 | 2 / 0 | `[0.000, 3.333]` |
| Dual seed top-1 agreement | 28.194 | +0.417 | 7 | 1 / 0 | `[0.000, 1.250]` |
| Dual top-3 + local pass top-2 | **29.861** | **+2.083** | 17 | **3 / 0** | `[0.000, 5.000]` |
| Dual top-4 + local pass top-2 | 29.861 | +2.083 | 18 | 3 / 0 | `[0.000, 5.000]` |

The strongest zero-loss rule recovers:

- `7ed72f31_0`;
- `800d221b_0`;
- `b5ca7ac4_0`.

Only `3/17` replaced grids are known-correct. The rule is therefore also a
broad replacement mechanism whose public zero-loss result may depend on the
incumbent `attempt_1` already being correct.

## Task-disjoint check

The `dual top-k + local pass top-2` family was nested over `k=1..4`, selecting
`k` on four task folds and scoring only the held-out fold:

- full-panel best: `29.861`, delta `+2.083`;
- nested OOF: `29.028`, delta `+1.250`;
- selected `k`: `2, 3, 3, 3, 3` across the five folds.

The gap between the full-panel and nested scores is selection optimism. The
nested result remains positive, but it is too small and too concentrated to
serve as hidden-transfer evidence.

## Interpretation

Supported:

1. The two candidate sources are strongly complementary at the oracle level.
2. A directional cross-pool support rule is net positive in both directions.
3. A few answer-free consensus rules recover real outputs without public
   losses.
4. The strongest no-loss rules are still below the pre-registered `2.5`-point
   MDE after task-disjoint selection.

Not supported:

1. A production-ready selector exists.
2. The public gains will transfer to hidden tasks.
3. Low replacement precision is safe merely because no public loss was
   observed.
4. The `+2.083` full-panel result is an unbiased estimate of deployment gain.

## Next gate

Before any dev request, a successor must add one of:

- independent evidence on a transformed or otherwise held-out task panel;
- a verifier with materially higher changed-output precision;
- candidate generation that adds correct grids rather than selecting broadly;
- a reduction in total runtime or candidate-pool cost that creates a separate
  mechanism-level advantage.

Tuning another quantile, `top_k`, or probability threshold on the same 120
public tasks does not satisfy this gate.

## Evidence

- machine report: `research/ARC2_CROSS_ARCHITECTURE_POOL_20261031.json`;
- selector: `src/audit_arc2_cross_architecture_pool.py`;
- tests: `tests/test_arc2_cross_architecture_pool.py`;
- prior Astra audit: `research/ARC2_ASTRA_LOCAL_AUDIT.json`;
- seed-0 archive:
  `research/vendor/nvarc-harness/runs/s0/cands_seed0.tar`;
- seed-1 archive:
  `research/vendor/nvarc-harness/runs/s1/cands_seed1.tar`.
