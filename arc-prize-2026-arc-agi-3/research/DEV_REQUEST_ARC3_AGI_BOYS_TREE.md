# ARC3 AGI Boys + tree dev request

Recorded:

- UTC: `2026-10-30T13:41:47Z`
- UTC+8: `2026-10-30T21:41:47+08:00`

Status: local-only; waiting for explicit user approval. No kernel has been
pushed and no scoring slot has been consumed.

## Candidate

- kernel: `intoxicatinglips/arc3-agi-boys-tree-advisor`
- package: `kaggle_kernels/arc3_agi_boys_tree_advisor/`
- control: `kaggle_kernels/arc3_agi_boys_public_control/`
- public lineage: AGI Boys v83, historical public score `35.35`
- notebook SHA-256:
  `80ceea26e4c26d3fdf496d318815eb4490cec08f0a4f1fef2c4db042486be6b7`
- treatment: only the bounded pure-NumPy v4 tree advisor
- tree gates: MOUSE-last abstain; `SPACE`/non-`SPACE` candidate-set-preserving
  reorder

## Single-pass dev criteria

- one private run on the ten-game AGI Boys dev panel;
- terminal status `COMPLETE`;
- all ten games have valid event/request streams;
- model and draft mounts report ready;
- `ARC3_TREE_DIRECTION_ADVISOR_STATUS.installed=true`;
- `triggers > 0`, `inferences > 0`, `injected > 0` where the matched event
  replay predicts opportunities;
- no tree `fail_open`, load error, malformed prompt, traceback, OOM, or
  timeout regression;
- no competition submission call;
- no scoring decision until the downloaded output is audited.

Any retry requires a new explicit approval.

## Approval phrase

`批准 ARC3 AGI Boys + tree dev，1 pass，不 scoring`

Matched causal option, if the remaining quota allows two kernels:

`批准 ARC3 AGI Boys tree vs control matched dev，每组 1 pass，不 scoring`

The matched plan is
`research/experiments/plans/arc3_agi_boys_tree_vs_control_dev.json`.

Conservative memory fallback alternative:

`批准 ARC3 memory tree modality dev，1 pass，不 scoring`

The local challenger is higher-upside but has no hidden-score evidence. The
existing memory-v3 tree finalist remains the conservative fallback.
