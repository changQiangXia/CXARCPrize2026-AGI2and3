# Scoring request: ARC2 Evgen V21 sparse experts

Recorded:

- UTC: `2026-11-02T05:42:00Z`
- UTC+8: `2026-11-02T13:42:00+08:00`

Status: `awaiting_explicit_user_approval`

Candidate:

`kaggle_kernels/candidate_arc2_evgen_v21_sparse_experts/`

Kernel:

`intoxicatinglips/arc2-evgen-v21-sparse-experts`

Recommended action after any required dev:

- submit the exact kernel/version to ARC2 competition scoring;
- do not alter the frozen notebook between dev and scoring;
- record the kernel version and submission ref immediately.

Why this candidate:

- scored Evgen dual-pass V21 base `32.64`;
- public family range `31.81-32.64`;
- exact-rule prefilter covers 76/240 test-shaped tasks after verified search;
- connector and code-pack experts add `+1.25` on the public evaluation replay;
- both experts pass 64 D4/color stress variants with zero failures;
- all deterministic layers preserve `attempt_1` and fail open independently.

Current blockers:

- no scoring authorization has been granted;
- the two earlier granted dev opportunities were spent on connector-only
  production/diagnostic kernels;
- this composite has not yet received a remote dev pass.

No submission is attempted by this document.
