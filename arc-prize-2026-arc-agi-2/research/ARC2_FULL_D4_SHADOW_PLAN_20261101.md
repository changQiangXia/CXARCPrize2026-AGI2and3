# ARC2 full-data D4 shadow adapter plan

Recorded:

- UTC: `2026-11-01T04:41:00Z`
- UTC+8: `2026-11-01T12:41:00+08:00`

Status: `prepared_contingent_on_24_task_gate`

## Why train a second adapter

The current D4 adapter excludes all 240 provided-test-shaped tasks to preserve a
task-disjoint confirmation set. Once that confirmation passes, the exclusion
has served its purpose. A separate final adapter can use all 1,000 public
training tasks while still excluding all 120 public-evaluation tasks.

This increases task coverage without creating public-evaluation leakage.

## Frozen training data

- tasks: `1,000`;
- rows: `8,000`;
- views: one deterministic colour permutation for each of eight D4 geometries;
- excluded public-evaluation tasks: `120`;
- dataset SHA-256:
  `27231accfdcc30eed3aa16943b076fcb748933741f0d49f82cdd45269c1ef0d9`.

Dataset:

`/root/arc2_artifacts/datasets/arc2_nabidnur_full_d4/train.jsonl`.

## Validation

Use the alternate 16-task public-evaluation panel:

- challenge SHA-256:
  `08277e01110db21b4475059f7c14897059fd6e3a2f4550cd69c22c39dc42cf18`;
- solution SHA-256:
  `fe611d04151903bc9ede2e73567ca42b70417b9f0148dca2f30f558d4300940f`;
- tasks/outputs: `16 / 18`.

The full-data adapter never sees any public-evaluation task, so this panel
remains task-disjoint. The alternate panel also reduces dependence on the
first adapter confirmation tasks.

## Promotion gate

The full-data adapter must:

- gain at least one exact output under safe or confident-novelty merge;
- lose zero incumbent solved outputs;
- keep attempt 1 byte-identical;
- complete all 16 tasks without timeout;
- be at least as useful as the already-confirmed holdout D4 adapter on this
  alternate panel.

Otherwise reject it and keep the holdout adapter.

No Kaggle action is authorized by this plan.
