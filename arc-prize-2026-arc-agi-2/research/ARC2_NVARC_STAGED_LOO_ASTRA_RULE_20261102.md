# ARC2 compact source-bound staged Astra/rule finalist

Recorded:

- UTC: `2026-11-02T01:21:25Z`
- UTC+8: `2026-11-02T09:21:25+08:00`

Status: `local_finalist_needs_remote_approval`

## What it combines

This compact candidate starts from the exact NVARC source used by the local
control and staged panels:

`kaggle_kernels/candidate_nvarc_adaptive/`

It adds:

- ordinary 128-step task TTT;
- staged 24-row leave-one-demonstration-out continuation;
- LOO learning rate `1e-5`;
- stable CRC32 scoring-augmentation seeds;
- Pacer tails enabled by default;
- source-bound rank-fusion selection;
- compressed Astra/D4 experts;
- verified structural V23 experts;
- exact-rule + object-remap union, applied last;
- attempt-2-only overlays with fail-open behavior.

## Candidate

Path:

`kaggle_kernels/candidate_arc2_nvarc_staged_loo_astra_rule/`

Kernel:

`intoxicatinglips/arc2-nvarc-staged-loo-astra-rule`

- notebook: `257,355` bytes;
- notebook SHA-256:
  `7627302a8a95172222a849f0d1a6fcb0503c3ee31b1732f9cad239e36df19f1c`;
- metadata SHA-256:
  `43a5618a29b0c4acb6781f1b66ef951732eaca33fc012f8c25ccbb2d959e5b30`;
- manifest SHA-256:
  `8d07aa3d8c671238b3426c4888a67c49ff7a5ab19ab318aff99b006224c60c10`;
- all overlay modules are compressed into the notebook and materialized
  before the finalizer.

## Local evidence

Source-bound four-task staged panel:

- control `25`;
- A-only `75`;
- tail-enabled `75`;
- zero selected losses.

Full 120-task CPU replay on the frozen NVARC-A pool:

| Arm | Task-normalized score | Solved outputs |
| --- | ---: | ---: |
| rank-fusion base | `26.9444` | `44` |
| Astra/D4 + structural V23 | `29.4444` | `47` |
| add exact-rule union | `29.4444` | `47` |

The Astra/structural stage made `3` attempt-2 promotions and changed `0`
attempt-1 values. The exact-rule union activated `0` outputs on this public
split, consistent with its independent test-shaped audit.

## Validation

Static validator passed:

- source binding to the NVARC control;
- unconditional staged activation;
- stable scoring seed;
- Pacer tails;
- compressed overlay payload completeness;
- Astra/V23 before exact rules;
- attempt-1 freeze and fail-open;
- notebook well below 1 MiB.

No push, dev, scoring or upload was performed. Remote action requires explicit
user approval.
