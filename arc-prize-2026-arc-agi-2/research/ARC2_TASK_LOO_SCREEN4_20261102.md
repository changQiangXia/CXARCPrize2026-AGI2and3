# ARC2 per-task leave-one-demonstration-out TTT screen

Recorded:

- UTC: `2026-11-01T20:19:46Z`
- UTC+8: `2026-11-02T04:19:46+08:00`

Status: `screen_pass_mixed_ttt_preservation_failed`

## Mechanism

For each visible demonstration in a task:

1. remove that demonstration from the context;
2. put it in the final query position;
3. use its already-visible output as the completion;
4. add one D4/colour-permutation augmentation block.

The ordinary 128-sequence task-TTT corpus is preserved.  For tasks with three
to five demonstrations, the LOO rows add roughly 19-31% training sequences,
without adding another full decode pass.

This is legal task-local adaptation: only demonstrations already present in
the task are used.  No task ID, answer table, evaluation label, or RAG lookup
is used.

## Fixed A-only screen

Tasks:

```text
8f3a5a89  31f7f899  332f06d7  800d221b
```

The deployment candidate is Koushik one-pass TTT, so the audit filters the
optional NVARC suffix-B rows and scores only A-pass candidates.  Labels are
opened after all four A candidates are frozen.

| Task | Control selected | LOO selected exact | Truth rank in LOO pool |
| --- | --- | --- | ---: |
| `8f3a5a89_0` | no | yes | `2` |
| `31f7f899_0` | no | yes | `2` |
| `332f06d7_0` | no | no | absent |
| `800d221b_0` | no | yes | `1` |

Control score: `0.0`.

LOO A-only score: **`75.0`**.

The treatment selected three exact outputs with zero selected losses:

- `8f3a5a89_0`;
- `31f7f899_0`;
- `800d221b_0`.

`8f3a5a89` and `31f7f899` were also observed with the independent adapter
branch.  `800d221b` is the important new result: the base candidate pool
contained the truth only at rank 4, while the LOO one-pass top-2 selected it.

## Runtime

All four A tasks completed without timeout:

| Task | Steps | Seconds |
| --- | ---: | ---: |
| `8f3a5a89` | `152` | `169.6` |
| `31f7f899` | `152` | `167.7` |
| `332f06d7` | `160` | `272.4` |
| `800d221b` | `152` | `520.7` |

Training-step increase over the ordinary 128-sequence corpus is concentrated
in the LOO rows and remains modest.

## Candidate

Shadow candidate:

`kaggle_kernels/candidate_arc2_koushik_task_loo_object_union_skip/`

Kernel:

`intoxicatinglips/arc2-koushik-task-loo-object-union-skip`

- notebook SHA-256:
  `628c40327a224b908e7d287ef6596adebbb05317af98fce35e0d1370f3ac686d`;
- notebook size: `926,531` bytes;
- metadata SHA-256:
  `9ee63c43d74478ca1c9d95d4e0b84ff892be67ab4522a16c4e99850aa9cb1d0f`;
- manifest SHA-256:
  `bb2d97df26cd1834fa958e1127ec3bcf1de98c57632317526d0ba941853ad03f`;
- static validator: all checks pass;
- full regression before final candidate creation: `218 passed`.

Version 1 was pushed as a dev run at `2026-11-01T20:12:59Z`.

## Remaining gate

The mechanism replaces the one-pass model candidate, so it is not
nonregressive by construction.  Before scoring, verify preservation of the
dev control `6e453dd6`.

Preservation A-pass result:

- control: `100%`, attempt 1 exact;
- LOO TTT: `100%`, attempt 1 exact;
- no timeout;
- no selected loss.

Artifact:

`research/ARC2_LOO_PRESERVATION_6E_A_ONLY_20261102.json`

Additional preservation controls:

- `bf45cf4b_0`: control exact, mixed-LOO exact;
- `eee78d87_0`: control exact, mixed-LOO **lost** (only two unique
  candidates and neither was truth).

Therefore the current mixed-corpus LOO candidate is not nonregressive and
must not be used for scoring.  Its pushed dev run remains a pipeline check
only.  The next hypothesis is staged adaptation: train the ordinary task TTT
first, then continue from those weights on LOO rows at a lower learning rate.
This keeps the same training-step budget while reducing displacement of the
base solution.

The pushed dev kernel also contains the two positive screen tasks
`31f7f899` and `8f3a5a89`, so its dev score should be `100%` only if the new
mechanism preserves the control solve while adding both gains.

Scoring cannot be submitted yet because the daily scoring slot was already
consumed by ref `57882265`.
