# ARC2 public LOO symbolic audit

Recorded:

- UTC: `2026-11-01T06:39:00Z`
- UTC+8: `2026-11-01T14:39:00+08:00`

Status: `reject_public_loo_for_current_public_eval`

## Source

Extracted `symbolic_loo.py` from the public kernel
`sushanthtiruvaipati/arc-agi-2-triple-pass-nvarc-sota-35-9-lb`.

The source contains:

- 65+ parameter-free and inferred DSL primitives;
- object-centric operations;
- relational transduction;
- leave-one-demonstration-out verification;
- macro mining;
- MDL/two-attempt selection.

## Public evaluation run

Command-equivalent run over all 120 public-evaluation challenges:

- tasks: `120`;
- budget per task: `0.12s`;
- wall time: `15.17s`;
- train-consistent tasks: `0`;
- LOO-verified tasks: `0`;
- macros mined: `0`;
- predictions with verified gate: none.

A second run at `1.0s` per task over the same 120 tasks completed in
`120.71s` with train-consistent `0`, LOO-verified `0`, and macros `0`.
Increasing search budget therefore does not rescue the branch on this public
distribution.

The source was imported locally; evaluation labels were not provided to the
solver. The public title's 35.9 score therefore cannot be attributed to this
symbolic branch on the current public-evaluation distribution.

## Artifacts

- source:
  `/root/arc2_artifacts/public_kernel_sushanth/symbolic_loo.py`;
- raw results:
  `/root/arc2_artifacts/public_kernel_sushanth/symbolic_loo_public_eval.json`.

No Kaggle API action, kernel push, dev run, dataset upload, or scoring
submission was performed.
