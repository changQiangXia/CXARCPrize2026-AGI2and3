# ARC2 Astra no-prefilter shadow audit

Recorded:

- UTC: `2026-10-30T14:08:39Z`
- UTC+8: `2026-10-30T22:08:39+08:00`

## Purpose

The production Astra pipeline applies `structural_colors` before LOO and
reconstruction. This shadow audit disables only that prefilter to determine
whether it suppresses supported candidates.

## Training result

On 1,000 public training tasks / 1,076 outputs:

- production prefilter: `1` candidate (`ff805c23`), exact;
- no prefilter: `2` candidates (`ff805c23`, `f9012d9b`), both exact;
- `1,074` outputs still abstain;
- no observed false positive in either shadow set.

`f9012d9b` is therefore a training-only extra candidate.

## Evaluation result

On 120 public evaluation tasks / 172 outputs, disabling the prefilter still
produces only one candidate:

- `0934a4d8:0`;
- exact;
- zero false positives;
- `171` abstains.

No new evaluation candidate appears.

## Decision

Keep the production structural prefilter and strict Astra gate. The extra
training candidate is a useful counterexample for future decomposition work,
but does not establish evaluation or hidden transfer. Do not broaden Astra
from this result.

Artifacts:

- `research/ARC2_ASTRA_NOPREFILTER_TRAINING_20261030.json`
- `research/ARC2_ASTRA_NOPREFILTER_EVAL_20261030.json`

No Kaggle push, dev run, or scoring submission was performed.
