# ARC2 conditional C-pass shadow

Recorded:

- UTC: `2026-10-30T15:31:23Z`
- UTC+8: `2026-10-30T23:31:23+08:00`

## Decision

Build a shadow-only candidate that keeps the exact Koushik v1 + Astra
finalist, then conditionally runs one C pass after the main pass:

- candidate:
  `kaggle_kernels/candidate_arc2_koushik_v1_conditional_c/`;
- kernel: `intoxicatinglips/arc2-koushik-v1-conditional-c`;
- tail gate: bottom 40% KGMon confidence and top-1 support at most 3;
- tail cap: 32 tasks;
- tail seeds: train `31`, LoRA `211`, eval `47`, scoring augmentation
  `31047`;
- suffix: `.p3`;
- selection: keep one whole pass's top-2; no cross-pass score pooling;
- minimum remaining runtime: 1,800 seconds;
- any failure skips the tail pass and leaves primary candidate files intact.

No remote run or scoring was performed. Promotion status is `shadow_only`.

## Targeted evidence

The exact local three-output selector panel produces:

- `6e453dd6`: top support 5, KGMon top-1 correct;
- `53fb4810`: top support 10, KGMon top-1 correct;
- `b5ca7ac4`: top support 2, correct grid absent from primary top-2.

Applying the gate selects only `b5ca7ac4` for a C pass.

The archived independent C pass for this output:

- puts the correct grid at KGMon rank 2;
- has a stronger top-1 KGMon score than the exact primary pass
  (`-3.6986` versus `-5.0950`).

Selecting the stronger whole pass therefore recovers `b5ca7ac4_0` without
combining candidate support across passes.

## Why the gate is conservative

An earlier plain bottom-40% gate would also have rerun `6e453dd6` because its
top-1 score is negative despite support 5. The support cap removes that false
positive. The method never switches unless:

1. primary top-1 is in the low-confidence quantile;
2. primary top-1 support is at most 3;
3. the independent tail pass has a strictly stronger top-1 KGMon score.

## Validation

- selector tests: `4 passed`;
- full ARC2 suite: `35 passed`;
- candidate validator all green;
- runtime-cell dry-run executed with the training subprocess stubbed:
  - only `b5ca7ac4` selected;
  - `.p3` suffix and all C seeds propagated;
  - stale worker sentinels removed;
  - starter command invoked exactly once;
- exact panel chooses only `b5ca7ac4`;
- archived C truth is in top-2;
- integrated gated selection recovers truth;
- Astra overlay preserves the recovered truth and leaves attempt 1 unchanged;
- Astra modules and attempt-1 guard remain byte-exact;
- no hidden-score or end-to-end tail-pass claim.

Evidence:

- `research/ARC2_CONDITIONAL_C_VALIDATION.json`
- `research/ARC2_CONDITIONAL_C_RUNTIME_DRY_RUN.json`
- `research/experiments/plans/arc2_conditional_c_shadow.json`
