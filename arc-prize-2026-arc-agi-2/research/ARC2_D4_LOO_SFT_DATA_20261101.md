# ARC2 D4 leave-one-demonstration-out SFT data

Recorded:

- UTC: `2026-11-01T03:12:00Z`
- UTC+8: `2026-11-01T11:12:00+08:00`

Status: `dataset_ready_training_pending`

## Why this dataset

The public ARC-AGI evidence repeatedly favors representation-changing test-time
adaptation over additional selector thresholds. The earlier 256-example
leave-one-demonstration-out pilot was too small, while the public 128-view
corpus adapter used four views selected from the four rotation geometries.

This dataset converts every available demonstration into a held-out query:

1. remove one demonstration from a public training task;
2. keep the remaining demonstrations as context;
3. ask the pinned ARC model to reconstruct the removed output;
4. apply all eight D4 geometries;
5. apply one deterministic colour permutation per geometry.

It trains the same operation required at inference without introducing a new
base model or using answer-bearing evaluation/test tasks.

## Frozen data

- tasks: `760`;
- excluded public-evaluation tasks: `120`;
- excluded provided-test-shaped tasks: `240`;
- rows: `19,719`;
- minimum rows per task: `16`;
- maximum rows per task: `80`;
- token range: `36–7,464`;
- dataset size: `31,183,693` bytes;
- dataset SHA-256:
  `2893f5972edec5e9758ed000902e45176cf036c80d5b436dd2ea8c1427bbba80`.

The eight geometry counts differ by at most one row because one duplicate
text was removed.

## Leakage checks

- task-ID intersection with public evaluation: `0`;
- task-ID intersection with the 240 provided-test-shaped tasks: `0`;
- labels used for construction: demonstration outputs already visible inside
  each training task;
- evaluation and provided-test labels were not read by the builder.

## Artifacts

- builder: `src/build_arc2_d4_loo_sft_dataset.py`;
- tests: `tests/test_build_arc2_d4_loo_sft_dataset.py`;
- dataset:
  `/root/arc2_artifacts/datasets/arc2_d4_loo_holdout240/train.jsonl`;
- manifest:
  `/root/arc2_artifacts/datasets/arc2_d4_loo_holdout240/manifest.json`;
- registered experiment:
  `research/experiments/plans/arc2_d4_loo_holdout_sft.json`.

The dataset is on the system volume because the data volume has less than
2 GB free.

No Kaggle API action, kernel push, dataset upload, dev run or scoring
submission was performed.
