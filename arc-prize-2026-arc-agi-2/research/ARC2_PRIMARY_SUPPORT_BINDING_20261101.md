# ARC2 primary support binding fix

Recorded:

- UTC: `2026-11-01T05:25:00Z`
- UTC+8: `2026-11-01T13:25:00+08:00`

Status: `fixed_and_regression_tested`

## Defect

The finalizer pins `attempt_1` to the primary A top-1. The earlier diversity
selector, however, could compute its 75% support gate and adapter anchor from a
different A+B fused top-1. It also re-selected the base attempts even when the
adapter never fired.

That mismatch is observable under a source-level stress proxy. With an
independent NVARC seed serving as the adapter, the old rule lost the exact
`36a08778_1` attempt 2 even though primary support for the pinned answer was
only `3/24`.

## Fix

The anchored finalizer now:

1. starts from the exact Qwen baseline submission and deep-copies it;
2. leaves every output byte-for-byte unchanged unless the adapter gate fires;
3. requires the baseline attempt 1 to equal primary A top-1;
4. computes support on the complete A+B pool using that same answer;
5. requires the adapter's top-1 to equal that answer before trusting a novel
   adapter grid;
6. changes only attempt 2.

The frozen legacy selector source is unchanged, preserving existing candidate
artifact validation. The corrected logic lives in
`src/arc2_anchored_diversity_selector.py`.

## Regression evidence

- pilot 8: `31f7f899_0` still gained, zero losses;
- confirmation 16: `8f3a5a89_0` still gained, zero losses;
- external seed-0 proxy: zero losses, zero gains;
- external seed-1 proxy: zero losses, gained `8f3a5a89_0`;
- the previous `36a08778_1` loss is gone;
- full project regression: `161 passed`.

The corrected candidate shell is:

`kaggle_kernels/candidate_arc2_d4_adapter_anchored_astra/`

Notebook SHA-256:
`a8851465f73b2d6e24d1fd6d62257f5b7bdcdc712861c446d08410a2650355e7`.

No Kaggle push, dev run, dataset upload, or scoring submission was performed.
