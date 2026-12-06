# ARC2 Astra public-training precision

Recorded:

- UTC: `2026-10-30T14:07:00Z`
- UTC+8: `2026-10-30T22:07:00+08:00`

## Scope

The Astra D4 context-completion expert was run before its confidence gate on
all 1,000 public training tasks and 1,076 test outputs. Training truth was used
only after candidate generation to measure exactness.

## Result

- outputs: `1,076`;
- shape/mask prefilter abstains: `1,071`;
- surviving candidates: `1`;
- task: `ff805c23`;
- exact candidates: `1/1`;
- false positives: `0`.

The one candidate has `best=287`, `mask_area=25`, and `runner_up=15`, so it
comfortably passes the existing `best>=50`, `best>=3*mask`, and
`best>=4*runner` gate.

## Decision

- retain the sparse structural Astra rule and its existing confidence gate;
- do not generalize or relax the mask/output preconditions based on one
  candidate;
- treat the training result as precision evidence, not hidden-score evidence.

Artifact:
`research/ARC2_ASTRA_TRAINING_PRECISION_20261030.json`.

No Kaggle push, dev run, or scoring submission was performed.
