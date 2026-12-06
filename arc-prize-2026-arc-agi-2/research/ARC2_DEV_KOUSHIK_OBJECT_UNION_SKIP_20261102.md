# ARC2 dev run: Koushik object-union skip

Recorded:

- UTC: `2026-11-01T19:10:44Z`
- UTC+8: `2026-11-02T03:10:44+08:00`

Status: `dev_complete_scoring_pending`

## Candidate

Kernel:

`intoxicatinglips/arc2-koushik-astra-object-union-skip`

Version: `1`

Local package:

`kaggle_kernels/candidate_arc2_koushik_aggressive_object_union_skip/`

The candidate is based on the scored Koushik/Astra lineage and adds the
audited exact-rule, object-remap and verified-search union:

- test-shaped exact outputs: `82`;
- fully covered test-shaped tasks: `76/240`;
- task-normalized rule floor: `31.6667`;
- full-training audit: `346` exact outputs / `328` tasks / wrong `0`;
- `attempt_1` byte-frozen;
- only `attempt_2` may be replaced;
- multiple distinct rules abstain;
- rule/search precompute failure falls back to the model path.

## Pre-push checks

- static validator: all checks pass;
- notebook SHA-256:
  `98ae73539edd31367215d005e0b90501837bba8d62223a60b0149d9a8957345f`;
- metadata SHA-256:
  `b01bb90f8b583d23bb8b91fc84b94d157ebe2401b1168b81deab75db7840564a`;
- manifest SHA-256:
  `7144232bfce29e9b89300924d327157ed11fc863fd6c5f9f92556dd69976d714`;
- notebook size: `922,935` bytes;
- complete local regression: `216 passed`;
- Kaggle daily scoring limit reported by SDK: `1`;
- no prior submission was found in the external submission-history log.

## Authorization and submission

The user explicitly authorized a good candidate to run dev first and to submit
scoring immediately after dev finishes.

Dev execution status: `KernelWorkerStatus.COMPLETE`.

Scoring submission:

- ref: `57882265`;
- submitted UTC: `2026-11-01T19:45:28.643000Z`;
- status at receipt inspection: `SubmissionStatus.PENDING`;
- public score: not yet populated;
- daily submissions remaining after submit: `0`.

The dev status monitor was stopped after the scoring receipt was confirmed, to
avoid unnecessary Kaggle polling.
