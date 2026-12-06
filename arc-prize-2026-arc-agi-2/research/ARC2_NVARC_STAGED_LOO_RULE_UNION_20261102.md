# ARC2 source-bound NVARC staged LOO + rule union

Recorded:

- UTC: `2026-11-01T23:39:48Z`
- UTC+8: `2026-11-02T07:39:48+08:00`

Status: `local_finalist_not_submitted`

## Mechanism

This candidate combines the source-bound NVARC staged-LOO solver with the
audited exact-rule/object-remap union:

- ordinary per-task TTT;
- staged 24-row leave-one-demonstration-out continuation;
- LOO learning rate `1e-5`;
- crc32 scoring-augmentation seed;
- Pacer tails enabled by default;
- rank-fusion candidate selection;
- exact-rule union only on `attempt_2`;
- `attempt_1` byte-frozen;
- rule overlay fails open and writes diagnostics.

## Candidate artifacts

Path:

`kaggle_kernels/candidate_arc2_nvarc_staged_loo_rule_union/`

Kernel:

`intoxicatinglips/arc2-nvarc-staged-loo-rule-union`

- notebook: `989,041` bytes;
- notebook SHA-256:
  `6ba627012192236a658129a1ced3fd45720496863eaef4573bcabae9e5ba3ce8`;
- metadata SHA-256:
  `fc9148bd8b426df59fefeb8903c7ed47d1979527a1389ecb626e8e5cea0efef2`;
- manifest SHA-256:
  `6bbd82b063f6753381ba1af2b0ab2cab83910b1d9660486309787fc4d5659d16`.

The candidate is below the 1 MiB limit with 10,959 bytes of margin.

## Evidence

The source-bound base candidate passed the four-task panel at `75` in both
A-only and tail-enabled runs, with zero selected losses. The exact-rule union
is independently audited at:

- test-shaped `82` exact outputs / `76` tasks / floor `31.6667`;
- full training `346` exact outputs / `328` tasks / wrong `0`;
- public evaluation: no unique rule firing on the 120-task panel.

The rule union therefore does not claim an improvement on the public
evaluation panel. It is a hidden-test-shaped hedge, protected by the unique
grid gate and attempt-1 freeze.

CPU smoke on the four-task staged submission:

- rule replacements: `0`;
- rule diagnostics: empty;
- attempt-1 changed: `false`;
- submission key set changed: `false`.

## Gate status

Static validator passed every check, including:

- source-bound NVARC modules;
- staged activation;
- stable seed;
- Pacer tail default;
- rule module presence;
- overlay after rank-fusion selection;
- attempt-1 guard;
- fail-open;
- under one MiB.

No push, dev, scoring or upload was performed. Remote execution requires
explicit user approval.
