# ARC2 public model and solver refresh

Recorded:

- UTC: `2026-11-01T00:05:26Z`
- UTC+8: `2026-11-01T08:05:26+08:00`

## Purpose

Search for independent candidate generators after the official TRM and K2
checkpoints failed to add exact coverage.

## Nabidnur verified-primitive branch

Source:

- `Nabidnur/arc-agi-2-solver-qwen3-4b`, MIT/other model card;
- toolkit source only, `324 KB`;
- `symmetry_fill`, `hole_recolor`, and `path_propagation`.

All predictions were independently required to reproduce every demonstration
and collapse to one unique test grid.

Result on the 120-task public evaluation:

- unique verified predictions: `4`;
- exact predictions:
  `36a08778_0`, `36a08778_1`, `981571dc_0`, `aa4ec2a5_0`;
- exact outputs outside the Qwen candidate pool: `0`;
- safe duplicate-slot gains: `0`;
- aggressive gains/losses: `0 / 0`.

Decision: reject as redundant with the incumbent.

Evidence:

- `research/ARC2_NABIDNUR_PRIMITIVES_AUDIT_20261101.json`
- `src/audit_arc2_nabidnur_primitives.py`

## Trelis TRM all-200k

Source:

- `Trelis/TRM-ARC-AGI-II-all-200k`;
- TRM trained for 200k evaluations on a public ARC-AGI-2 mixture.

All 40 published evaluator checkpoints were scored on their 10-task public
evaluation panel. From step `38,488` onward, every checkpoint was flat at
`10.0%` task mean (`2/16` exact outputs), solving only `71e489b6`.

This matches the approximate 10% official TRM TTT operating point and does not
motivate downloading the 2.47 GB checkpoint. Decision: reject for candidate
generation and ranking.

## Verantyx pure-DSL solver

Source:

- `kofdai/Verantyx-arc-agi2-7.4`, MIT;
- no neural network, pure Python DSL/CEGIS;
- model card reports `74/1000 = 7.4%` on the public training split.

Independent public-evaluation replay:

- tasks attempted: `19/120`;
- verified-program tasks: `19`;
- exact tasks: `0/120`;
- generated candidates across all tasks: `8,119`.

Decision: reject. Training-split neighborhood lookup does not transfer to the
ARC-AGI-2 evaluation distribution.

## Other checked sources

- `gaoxin492/TinyRecursiveModels-ARC-AGI-2`: model card reports `3.33%` pass@2,
  below the official TRM result.
- `ritwika96/arc-agi2-joint-loopvit-hybrid-trainium-v2`: metrics through step
  `545` report zero exact grids; not a usable checkpoint.
- `Omnisensai/arc-agi2-v1-stage-r1`: a Qwen2.5-Coder-14B LoRA, not a complete
  local base checkpoint and without transfer evidence.
- Trelis Qwen3-4B ARC experiments are full ~8 GB model snapshots based on
  generic `unsloth/Qwen3-4B`, not the stronger grids15 checkpoint.

## Decision

No independently sourced model or symbolic branch from this refresh adds
public-evaluation coverage over the current Qwen/Astra pool. Do not promote or
spend a remote dev slot on these branches.

All checks were local. No Kaggle API polling, kernel push, dataset upload,
dev submission or scoring submission was performed.
